from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter

from app.core.context import CurrentUser
from app.modules.trainers import service as trainers
from app.modules.training import logs, schedules, schemas
from app.modules.training import service as training

router = APIRouter(tags=["training"])


@router.get("/training/profile", response_model=schemas.FitnessProfileOut | None)
def read_profile(user: CurrentUser) -> schemas.FitnessProfileOut | None:
    """USR-10: the five answers, or null before they are given. The person's own only."""
    profile = training.own_profile(user.session, user.user_id)
    return schemas.FitnessProfileOut.model_validate(profile) if profile else None


@router.put("/training/profile", response_model=schemas.FitnessProfileOut)
def save_profile(body: schemas.FitnessProfileIn, user: CurrentUser) -> schemas.FitnessProfileOut:
    answers = body.model_dump(exclude={"health_consent"})
    profile = training.save_profile(
        user.session, user_id=user.user_id, answers=answers, health_consent=body.health_consent
    )
    return schemas.FitnessProfileOut.model_validate(profile)


@router.put("/training/health-consent", status_code=204)
def set_health_consent(body: schemas.HealthConsentIn, user: CurrentUser) -> None:
    """B11: give or withdraw consent for health answers; withdrawing erases them."""
    training.set_health_consent(user.session, user.user_id, body.is_given)


@router.post("/me/training-data/delete", status_code=204)
def delete_training_data(user: CurrentUser) -> None:
    """USR-15: erase the person's training data, trainer items and diet included, and keep the account."""
    training.delete_training_data(user.session, user.user_id)
    trainers.delete_own_assignments(user.session, user.user_id)
    trainers.delete_own_diet(user.session, user.user_id)


@router.get("/training/templates", response_model=list[schemas.TemplateOut])
def list_templates(user: CurrentUser) -> list[dict[str, Any]]:
    """APP-7: reviewed ready-made weekly plans."""
    return schedules.templates_for_people(user.session)


@router.get("/training/schedule", response_model=schemas.ScheduleOut | None)
def read_schedule(user: CurrentUser) -> dict[str, Any] | None:
    """USR-11: the person's schedule with next-step hints, or null before they have one."""
    return schedules.own_schedule(user.session, user.user_id)


@router.put("/training/schedule", response_model=schemas.ScheduleOut)
def save_schedule(body: schemas.ScheduleIn, user: CurrentUser) -> dict[str, Any]:
    """USR-11: save the person's own changes; 409 stale if it changed elsewhere."""
    return schedules.save(user.session, user.user_id, body=body.model_dump())


@router.post("/training/schedule/suggest", response_model=schemas.ScheduleOut)
def suggest_schedule(user: CurrentUser) -> dict[str, Any]:
    """USR-10: a schedule from the five answers, replacing the current one."""
    return schedules.suggest(user.session, user.user_id)


@router.post("/training/schedule/from-template", response_model=schemas.ScheduleOut)
def schedule_from_template(body: schemas.FromTemplateIn, user: CurrentUser) -> dict[str, Any]:
    """APP-7: fill a ready-made plan for this person, replacing the current schedule."""
    return schedules.from_template(user.session, user.user_id, body.slug)


@router.put("/training/logs/{log_id}", response_model=schemas.LogOut)
def save_log(log_id: UUID, body: schemas.LogIn, user: CurrentUser) -> dict[str, Any]:
    """USR-12: store a workout under the id the phone made; sending it again changes nothing."""
    return logs.save_log(user.session, user_id=user.user_id, log_id=log_id, body=body.model_dump())


@router.get("/training/logs", response_model=list[schemas.LogOut])
def list_logs(user: CurrentUser) -> list[dict[str, Any]]:
    """USR-12: the latest workouts, newest first."""
    return logs.list_logs(user.session, user.user_id)


@router.get("/training/stats", response_model=schemas.StatsOut)
def read_stats(user: CurrentUser) -> dict[str, Any]:
    """USR-13: workouts done of planned, streak, progress and weight trend."""
    return logs.stats(user.session, user.user_id)


@router.put("/training/measurements/{measured_on}", response_model=schemas.MeasurementOut)
def save_measurement(measured_on: date, body: schemas.MeasurementIn, user: CurrentUser) -> dict[str, Any]:
    """APP-4: weight and measurements for one day; saving the day again replaces it."""
    return logs.save_measurement(user.session, user_id=user.user_id, measured_on=measured_on, values=body.model_dump())


@router.get("/training/measurements", response_model=list[schemas.MeasurementOut])
def list_measurements(user: CurrentUser) -> list[dict[str, Any]]:
    return logs.list_measurements(user.session, user.user_id)
