"""The person's training: for now the five questions (USR-10) behind the suggested schedule.

Personal data: every row belongs to a user, never to a gym (B4), and the owner and front
desk can never read it (B11). Schedules, workout logs and stats join in phase 9.
"""

from collections.abc import Collection
from typing import Any
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError
from app.modules.identity import service as identity
from app.modules.training import exercises, logs, rules, schedules
from app.modules.training.models import FitnessProfile

HEALTH = "health_data"
NOT_SAID = ["prefer_not_to_say"]


def _describe(profile: FitnessProfile, has_consent: bool) -> dict[str, Any]:
    return {
        "goal": profile.goal,
        "experience": profile.experience,
        "days_per_week": profile.days_per_week,
        "equipment": profile.equipment,
        "conditions": list(profile.conditions),
        "has_health_consent": has_consent,
        "needs_doctor": rules.needs_doctor(list(profile.conditions)),
    }


def own_profile(session: Session, user_id: UUID) -> dict[str, Any] | None:
    profile = session.get(FitnessProfile, user_id)
    if profile is None:
        return None
    return _describe(profile, HEALTH in identity.active_consents(session, user_id))


def save_profile(session: Session, *, user_id: UUID, answers: dict[str, Any], health_consent: bool) -> dict[str, Any]:
    """USR-10: save the five answers. Health answers (question 5) need the separate
    health_data consent (B11), given here; without it only "prefer not to say" is kept.
    Raises 422 invalid_input or health_consent_required."""
    conditions = list(answers["conditions"])
    problem = rules.conditions_problem(conditions)
    if problem:
        raise AppError("invalid_input", problem, 422, "conditions")
    if rules.needs_health_consent(conditions):
        if not health_consent:
            raise AppError("health_consent_required", "Agree to share health answers, or prefer not to say.", 422)
        identity.record_consent(session, user_id, HEALTH)
    profile = session.get(FitnessProfile, user_id, with_for_update=True)
    if profile is None:
        profile = FitnessProfile(user_id=user_id, version=0)
        session.add(profile)
    profile.goal = answers["goal"]
    profile.experience = answers["experience"]
    profile.days_per_week = answers["days_per_week"]
    profile.equipment = answers["equipment"]
    profile.conditions = conditions
    profile.updated_at = clock.now()
    profile.version += 1
    session.flush()
    return _describe(profile, HEALTH in identity.active_consents(session, user_id))


def set_health_consent(session: Session, user_id: UUID, is_given: bool) -> None:
    """B11: health consent can be withdrawn at any time. Withdrawing it erases the
    health answers at once, allergies included; the other answers stay."""
    if is_given:
        identity.record_consent(session, user_id, HEALTH)
        return
    identity.withdraw_consent(session, user_id, HEALTH)
    identity.privacy.erase_health_answers(session, user_id)


@identity.privacy.erases_health_answers
def _erase_conditions(session: Session, user_id: UUID) -> None:
    profile = session.get(FitnessProfile, user_id, with_for_update=True)
    if profile is not None and profile.conditions != NOT_SAID:
        profile.conditions = NOT_SAID
        profile.updated_at = clock.now()
        profile.version += 1


def delete_training_data(session: Session, user_id: UUID) -> None:
    """USR-15: the person deletes their training data (answers, schedule, workouts and
    measurements); the account stays. Repeating it changes nothing."""
    session.execute(delete(FitnessProfile).where(FitnessProfile.user_id == user_id))
    schedules.delete_schedule(session, user_id)
    logs.delete_personal_logs(session, user_id)
    identity.withdraw_consent(session, user_id, HEALTH)


identity.privacy.erases(delete_training_data)


@identity.privacy.exports("fitness_profile")
def _export_profile(session: Session, user_id: UUID) -> dict[str, Any] | None:
    return own_profile(session, user_id)


# --- For trainers (USR-14, TRN-10) -------------------------------------------------------


def shared_overview(session: Session, user_id: UUID, shares: Collection[str]) -> dict[str, Any]:
    """What a person shares with their accepted trainer, read only. The database lets a
    trainer read these rows only through an active engagement with that share (B4)."""
    is_training = "training" in shares
    return {
        "schedule": schedules.own_schedule(session, user_id) if is_training else None,
        "stats": logs.stats(session, user_id) if is_training else None,
        "measurements": logs.list_measurements(session, user_id) if "measurements" in shares else None,
        "profile": own_profile(session, user_id) if "health" in shares else None,
    }


def approved_exercise_names(session: Session) -> dict[str, str]:
    """EXL-8: names of approved exercises by slug; only these can be assigned."""
    return {row.slug: row.content["name"] for row in exercises.approved_rows(session)}
