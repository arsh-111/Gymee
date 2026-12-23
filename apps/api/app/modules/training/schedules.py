"""The person's weekly schedule (USR-10, USR-11, APP-7, Part A "How the training schedule
is suggested"). Personal data: one schedule per person, readable only by them (B4).

Suggestions use only approved templates and exercises, with fixed rules, so the same
answers always give the same schedule. People who report a heart condition, recent
surgery, pregnancy or chest pain get no automatic plan.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.settings import get_settings
from app.modules.identity import service as identity
from app.modules.training import exercises, logs, rules
from app.modules.training.models import FitnessProfile, Schedule

# Ready-made plans picked without the five questions assume a careful start (APP-7).
DEFAULT_ANSWERS = rules.Answers(
    goal="general_fitness", experience="new", days_per_week=3, equipment="full_gym", conditions=()
)


def _answers(profile: FitnessProfile | None) -> rules.Answers:
    if profile is None:
        return DEFAULT_ANSWERS
    if rules.needs_doctor(list(profile.conditions)):
        raise AppError(
            "see_doctor_first",
            "Please see a doctor before starting. You can still build your own schedule.",
            409,
        )
    return rules.Answers(
        goal=profile.goal,
        experience=profile.experience,
        days_per_week=profile.days_per_week,
        equipment=profile.equipment,
        conditions=tuple(profile.conditions),
    )


def _store(session: Session, user_id: UUID, *, name: str, source: str, days: list[dict[str, Any]]) -> Schedule:
    row = session.get(Schedule, user_id, with_for_update=True)
    if row is None:
        row = Schedule(user_id=user_id, version=0)
        session.add(row)
    row.name, row.source, row.days = name, source, days
    row.updated_at = clock.now()
    row.version += 1
    session.flush()
    return row


Last = dict[str, list[dict[str, Any]]]


def _hints(session: Session, user_id: UUID, row: Schedule) -> tuple[dict[str, dict[str, int]], bool, Last]:
    """Part A step 5: a small increase per exercise and whether to take an easier week,
    with each exercise's sets from last time."""
    settings = get_settings()
    steps = rules.Steps(
        weight_g=settings.TRAINING_WEIGHT_STEP_G,
        reps=settings.TRAINING_REPS_STEP,
        seconds=settings.TRAINING_SECONDS_STEP,
    )
    last = logs.last_sets_by_exercise(session, user_id)
    hints: dict[str, dict[str, int]] = {}
    for day in row.days:
        for item in day["items"]:
            step = rules.next_step(item, last.get(item["exercise"], []), steps)
            if step:
                hints[item["exercise"]] = step
    today = logs.personal_today()
    # Count only days since the schedule last changed, so a new schedule never reports misses.
    changed_on = row.updated_at.astimezone(ZoneInfo(settings.PERSONAL_TIMEZONE)).date()
    window_start = max(today - timedelta(days=6), changed_on)
    done = len(logs.logs_since(session, user_id, window_start))
    planned = sum(1 for day in row.days if day["items"])
    window_days = (today - window_start).days + 1
    easier = rules.is_easier_week(planned, done, window_days, settings.TRAINING_MISSED_FOR_EASIER_WEEK)
    return hints, easier, last


def describe(session: Session, user_id: UUID, row: Schedule) -> dict[str, Any]:
    names = {r.slug: r.content["name"] for r in exercises.approved_rows(session)}
    hints, easier, last = _hints(session, user_id, row)
    return {
        "name": row.name,
        "source": row.source,
        "version": row.version,
        "easier_week": easier,
        "days": [
            {
                "name": day["name"],
                "items": [
                    {
                        **item,
                        "name": names.get(item["exercise"], item["exercise"]),
                        "next": hints.get(item["exercise"]),
                        "last": last.get(item["exercise"], []),
                    }
                    for item in day["items"]
                ],
            }
            for day in row.days
        ],
    }


def own_schedule(session: Session, user_id: UUID) -> dict[str, Any] | None:
    row = session.get(Schedule, user_id)
    return describe(session, user_id, row) if row else None


def suggest(session: Session, user_id: UUID) -> dict[str, Any]:
    """USR-10: a schedule from the five answers, replacing the current one. Raises 409
    answer_questions_first without answers, see_doctor_first for answers that need a
    doctor, and no_template when no reviewed template fits yet."""
    profile = session.get(FitnessProfile, user_id)
    if profile is None:
        raise AppError("answer_questions_first", "Answer the five questions first.", 409)
    answers = _answers(profile)
    templates = exercises.approved_templates(session)
    chosen = rules.choose_template(exercises.template_infos(templates), answers)
    if chosen is None:
        raise AppError("no_template", "No reviewed plan fits your answers yet. Build your own schedule.", 409)
    template = next(t for t in templates if t.slug == chosen.slug)
    days = rules.fill_days(template.content["days"], exercises.library_items(session), answers)
    row = _store(session, user_id, name=template.content["name"], source="suggested", days=days)
    return describe(session, user_id, row)


def templates_for_people(session: Session) -> list[dict[str, Any]]:
    """APP-7: the reviewed ready-made plans."""
    return [exercises.describe_template(row) for row in exercises.approved_templates(session)]


def from_template(session: Session, user_id: UUID, slug: str) -> dict[str, Any]:
    """APP-7: fill a chosen ready-made plan for this person, replacing the current schedule.
    Uses the five answers when given. Raises 404 for an unknown or unapproved template
    and 409 see_doctor_first."""
    template = next((t for t in exercises.approved_templates(session) if t.slug == slug), None)
    if template is None:
        raise not_found("template")
    answers = _answers(session.get(FitnessProfile, user_id))
    days = rules.fill_days(template.content["days"], exercises.library_items(session), answers)
    row = _store(session, user_id, name=template.content["name"], source="template", days=days)
    return describe(session, user_id, row)


def save(session: Session, user_id: UUID, *, body: dict[str, Any]) -> dict[str, Any]:
    """USR-11: the person's own edits: move days, swap, add or remove exercises, or a
    schedule built from scratch. `version` must match the stored one, so an edit made on
    another phone is never overwritten unseen. Raises 409 stale and 422 for exercises
    that are not in the approved library."""
    row = session.get(Schedule, user_id, with_for_update=True)
    current = row.version if row else 0
    if body["version"] != current:
        raise conflict("stale", "This schedule changed on another device. Reload it and try again.")
    known = {r.slug for r in exercises.approved_rows(session)}
    for day in body["days"]:
        for item in day["items"]:
            if item["exercise"] not in known:
                raise AppError("invalid_input", f"Unknown exercise: {item['exercise']}.", 422, "days")
    source = "own" if row is None or row.source == "own" or body.get("is_own") else row.source
    saved = _store(session, user_id, name=body["name"], source=source, days=body["days"])
    return describe(session, user_id, saved)


def delete_schedule(session: Session, user_id: UUID) -> None:
    """USR-15: erase the schedule; repeating it changes nothing."""
    session.execute(delete(Schedule).where(Schedule.user_id == user_id))


@identity.privacy.exports("schedule")
def _export_schedule(session: Session, user_id: UUID) -> dict[str, Any] | None:
    row = session.get(Schedule, user_id)
    return {"name": row.name, "source": row.source, "days": row.days} if row else None
