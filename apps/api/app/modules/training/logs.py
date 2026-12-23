"""Workout logs, body measurements and training stats (USR-12, USR-13, APP-4).

Personal data (B4): every row belongs to the person, never to a gym, and row-level
security limits each query to the signed-in person. Weights are whole grams.
"""

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError
from app.core.settings import get_settings
from app.modules.identity import service as identity
from app.modules.training import exercises, stats_rules
from app.modules.training.models import BodyMeasurement, Schedule, WorkoutLog
from app.modules.training.stats_rules import Log

LOG_LIST_LIMIT = 60
STATS_WEEKS = 26
MEASURE_FIELDS = ("weight_g", "waist_mm", "chest_mm", "arm_mm", "hips_mm", "thigh_mm")


def personal_today() -> date:
    return clock.today_in(get_settings().PERSONAL_TIMEZONE)


def describe_log(row: WorkoutLog) -> dict[str, Any]:
    return {
        "id": row.id,
        "performed_on": row.performed_on,
        "day_name": row.day_name,
        "sets": row.sets,
        "finished_at": row.finished_at,
    }


def _check_sets(session: Session, sets: list[dict[str, Any]]) -> None:
    known = {row.slug for row in exercises.approved_rows(session)}
    unknown = sorted({entry["exercise"] for entry in sets} - known)
    if unknown:
        raise AppError("invalid_input", f"Unknown exercise: {unknown[0]}.", 422, "sets")


def save_log(session: Session, *, user_id: UUID, log_id: UUID, body: dict[str, Any]) -> dict[str, Any]:
    """USR-12: store one workout under the id the phone made. Sending the same workout
    again changes nothing (rule 4); sending a changed one replaces it. Raises 422 for a
    date in the future or an unknown exercise, and 409 log_id_taken if the id is not free."""
    if body["performed_on"] > personal_today() + timedelta(days=1):
        raise AppError("invalid_input", "The workout date is in the future.", 422, "performed_on")
    _check_sets(session, body["sets"])
    row = session.get(WorkoutLog, log_id, with_for_update=True)
    fields = {key: body[key] for key in ("performed_on", "day_name", "sets", "finished_at")}
    if row is None:
        row = WorkoutLog(id=log_id, user_id=user_id, updated_at=clock.now(), **fields)
        try:
            with session.begin_nested():
                session.add(row)
        except IntegrityError as exc:
            # The id belongs to someone else's workout, which this person cannot see.
            raise AppError("log_id_taken", "Use a new id for this workout.", 409) from exc
    elif any(getattr(row, key) != value for key, value in fields.items()):
        for key, value in fields.items():
            setattr(row, key, value)
        row.updated_at = clock.now()
    session.flush()
    return describe_log(row)


def list_logs(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    query = (
        select(WorkoutLog)
        .where(WorkoutLog.user_id == user_id)
        .order_by(WorkoutLog.performed_on.desc(), WorkoutLog.updated_at.desc())
        .limit(LOG_LIST_LIMIT)
    )
    return [describe_log(row) for row in session.scalars(query)]


def logs_since(session: Session, user_id: UUID, since: date) -> list[Log]:
    query = select(WorkoutLog).where(WorkoutLog.user_id == user_id, WorkoutLog.performed_on >= since)
    return [Log(performed_on=row.performed_on, sets=row.sets) for row in session.scalars(query)]


def last_sets_by_exercise(session: Session, user_id: UUID) -> dict[str, list[dict[str, Any]]]:
    """Each exercise's sets from the latest workout that included it (Part A step 5)."""
    latest: dict[str, list[dict[str, Any]]] = {}
    query = (
        select(WorkoutLog)
        .where(WorkoutLog.user_id == user_id)
        .order_by(WorkoutLog.performed_on.desc(), WorkoutLog.updated_at.desc())
        .limit(LOG_LIST_LIMIT)
    )
    for row in session.scalars(query):
        done_here: dict[str, list[dict[str, Any]]] = {}
        for entry in row.sets:
            done_here.setdefault(entry["exercise"], []).append(entry)
        for slug, sets in done_here.items():
            latest.setdefault(slug, sets)
    return latest


def first_log_date(session: Session, user_id: UUID) -> date | None:
    query = select(WorkoutLog.performed_on).where(WorkoutLog.user_id == user_id).order_by(WorkoutLog.performed_on)
    return session.scalar(query.limit(1))


def describe_measurement(row: BodyMeasurement) -> dict[str, Any]:
    return {"measured_on": row.measured_on, **{key: getattr(row, key) for key in MEASURE_FIELDS}}


def save_measurement(
    session: Session, *, user_id: UUID, measured_on: date, values: dict[str, int | None]
) -> dict[str, Any]:
    """APP-4: weight and measurements for one day. Saving the same day again replaces
    that day's entry. Raises 422 for a future date or an entry with nothing in it."""
    if measured_on > personal_today():
        raise AppError("invalid_input", "The date is in the future.", 422, "measured_on")
    if all(values.get(key) is None for key in MEASURE_FIELDS):
        raise AppError("invalid_input", "Enter at least one measurement.", 422)
    row = session.get(BodyMeasurement, (user_id, measured_on), with_for_update=True)
    if row is None:
        row = BodyMeasurement(user_id=user_id, measured_on=measured_on)
        session.add(row)
    for key in MEASURE_FIELDS:
        setattr(row, key, values.get(key))
    row.updated_at = clock.now()
    session.flush()
    return describe_measurement(row)


def list_measurements(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    query = select(BodyMeasurement).where(BodyMeasurement.user_id == user_id).order_by(BodyMeasurement.measured_on)
    return [describe_measurement(row) for row in session.scalars(query)]


def planned_per_week(session: Session, user_id: UUID) -> int:
    schedule = session.get(Schedule, user_id)
    return sum(1 for day in schedule.days if day["items"]) if schedule else 0


def stats(session: Session, user_id: UUID) -> dict[str, Any]:
    """USR-13: workouts done out of planned this week and month, the streak in weeks,
    progress on each exercise, training days per muscle group this week and the body
    weight trend."""
    today = personal_today()
    since = min(stats_rules.week_start(today) - timedelta(weeks=STATS_WEEKS), today.replace(day=1))
    logs = logs_since(session, user_id, since)
    planned = planned_per_week(session, user_id)
    week_done, month_done = stats_rules.done_counts(logs, today)
    rows = exercises.approved_rows(session)
    names = {row.slug: row.content["name"] for row in rows}
    muscles = {row.slug: tuple(row.content["muscles_main"]) for row in rows}
    progress = [
        {**entry, "name": names.get(entry["exercise"], entry["exercise"])}
        for entry in stats_rules.exercise_progress(logs)
    ]
    return {
        "today": today,
        "week": {"done": week_done, "planned": planned},
        "month": {"done": month_done, "planned": stats_rules.planned_in_month(planned, today)},
        "streak_weeks": stats_rules.streak_weeks(logs, planned, today),
        "exercises": progress,
        "muscle_days": stats_rules.muscle_days(logs, muscles, today),
        "weight": [
            {"measured_on": m["measured_on"], "weight_g": m["weight_g"]}
            for m in list_measurements(session, user_id)
            if m["weight_g"] is not None
        ],
    }


def delete_personal_logs(session: Session, user_id: UUID) -> None:
    """USR-15: erase workouts and measurements; repeating it changes nothing."""
    session.execute(delete(WorkoutLog).where(WorkoutLog.user_id == user_id))
    session.execute(delete(BodyMeasurement).where(BodyMeasurement.user_id == user_id))


@identity.privacy.exports("workouts")
def _export_logs(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    query = select(WorkoutLog).where(WorkoutLog.user_id == user_id).order_by(WorkoutLog.performed_on)
    return [describe_log(row) for row in session.scalars(query)]


@identity.privacy.exports("body_measurements")
def _export_measurements(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    return list_measurements(session, user_id)
