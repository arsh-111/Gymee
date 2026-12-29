"""Diet plans (Release 2: APP-6). The person keeps their food preference, allergies and
foods avoided; their accepted trainer reads them only when shared ('diet', USR-14) and
writes a diet plan. Each save is a new version, the newest shows, and like assignments
the plans stay in the person's history after the trainer goes (B4).
"""

from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict
from app.core.ids import new_id
from app.core.settings import get_settings
from app.modules.identity import service as identity
from app.modules.members import service as members
from app.modules.messages import service as messages
from app.modules.trainers import profiles
from app.modules.trainers.assignments import active_engagement
from app.modules.trainers.models import DietPlan, DietPreference, Engagement


def is_on() -> bool:
    return get_settings().FEATURE_DIET_PLANS


def require_diet() -> None:
    if not is_on():
        raise conflict("feature_off", "Diet plans are not available.")


def _describe_preferences(row: DietPreference | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {"food_preference": row.food_preference, "allergies": row.allergies, "foods_avoided": row.foods_avoided}


def _describe_plan(row: DietPlan | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": row.id,
        "trainer_name": row.trainer_name,
        "meals": list(row.meals),
        "note": row.note,
        "created_at": row.created_at,
    }


def save_preferences(
    session: Session, user_id: UUID, *, food_preference: str, allergies: str, foods_avoided: str, health_consent: bool
) -> dict[str, Any] | None:
    """APP-6, Part A "Member": the person's own answers, asked only for a diet plan.
    Allergies are a health answer, so they need that separate consent (B11), given here or
    before. Raises 422 health_consent_required."""
    require_diet()
    if allergies.strip():
        if not health_consent and "health_data" not in identity.active_consents(session, user_id):
            raise AppError("health_consent_required", "Agree to share your allergies, or leave them out.", 422)
        identity.record_consent(session, user_id, "health_data")
    row = session.get(DietPreference, user_id)
    if row is None:
        row = DietPreference(user_id=user_id, food_preference=food_preference)
        session.add(row)
    row.food_preference = food_preference
    row.allergies, row.foods_avoided = allergies.strip(), foods_avoided.strip()
    row.updated_at = clock.now()
    return _describe_preferences(row)


def own_diet(session: Session, user_id: UUID) -> dict[str, Any]:
    """APP-6: the person's newest diet plan from any trainer, and their own answers."""
    require_diet()
    newest = select(DietPlan).where(DietPlan.user_id == user_id).order_by(DietPlan.created_at.desc())
    plan = session.scalars(newest).first()
    return {"plan": _describe_plan(plan), "preferences": _describe_preferences(session.get(DietPreference, user_id))}


def trainee_diet(session: Session, engagement: Engagement) -> dict[str, Any] | None:
    """For the trainer of an active engagement: their newest plan for this trainee, and the
    trainee's answers only when shared (the database refuses the read otherwise)."""
    if not is_on():
        return None
    plan = session.scalars(
        select(DietPlan).where(DietPlan.engagement_id == engagement.id).order_by(DietPlan.created_at.desc())
    ).first()
    preferences = session.get(DietPreference, engagement.user_id) if "diet" in engagement.shares else None
    return {"plan": _describe_plan(plan), "preferences": _describe_preferences(preferences)}


def save_plan(
    session: Session,
    *,
    gym_id: UUID,
    user_id: UUID,
    engagement_id: UUID,
    meals: list[dict[str, Any]],
    note: str | None,
) -> dict[str, Any] | None:
    """APP-6: the trainer writes a new version of the trainee's diet plan; the trainee is
    told once a day at most. Raises 404 and 409 feature_off."""
    require_diet()
    trainer = profiles.own_trainer(session, gym_id, user_id)
    engagement = active_engagement(session, gym_id, trainer, engagement_id)
    row = DietPlan(
        id=new_id(),
        gym_id=gym_id,
        engagement_id=engagement.id,
        user_id=engagement.user_id,
        trainer_name=trainer.name,
        meals=meals,
        note=(note or "").strip() or None,
    )
    session.add(row)
    session.flush()
    member = members.get_member(session, gym_id, engagement.member_id)
    today = clock.today_in(members.gym_facts(session, gym_id).timezone)
    messages.notify_member(
        session,
        gym_id=gym_id,
        member_id=member.id,
        mobile=member.mobile,
        name=member.name,
        template="diet_plan_added",
        params={"trainer_name": trainer.name},
        dedupe_key=f"diet-plan:{engagement.id}:{today.isoformat()}",
    )
    return _describe_plan(row)


# --- The person's data (USR-15) --------------------------------------------------------


@identity.privacy.exports("diet")
def _export_diet(session: Session, user_id: UUID) -> dict[str, Any]:
    plans = session.scalars(select(DietPlan).where(DietPlan.user_id == user_id).order_by(DietPlan.created_at))
    return {
        "preferences": _describe_preferences(session.get(DietPreference, user_id)),
        "plans": [_describe_plan(p) for p in plans],
    }


def delete_own_diet(session: Session, user_id: UUID) -> None:
    """USR-15: the person deletes their training data, diet included."""
    session.execute(delete(DietPlan).where(DietPlan.user_id == user_id))
    session.execute(delete(DietPreference).where(DietPreference.user_id == user_id))


identity.privacy.erases(delete_own_diet)


@identity.privacy.erases_health_answers
def _erase_allergies(session: Session, user_id: UUID) -> None:
    session.execute(update(DietPreference).where(DietPreference.user_id == user_id).values(allergies=""))
