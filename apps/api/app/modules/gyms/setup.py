"""Gym settings, opening-day history, location and the setup checklist (GYM-5, ATT-19).

Imported by other modules only through gyms/service.py.
"""

from dataclasses import dataclass
from datetime import date, time
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import geo
from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.ids import new_id
from app.core.settings import get_settings
from app.modules.audit import service as audit
from app.modules.gyms.models import Gym, GymOpeningRule

EDITABLE = (
    "name",
    "address",
    "contact_number",
    "receipt_name",
    "receipt_prefix",
    "gst_number",
    "upi_id",
    "opens_at",
    "closes_at",
    "closed_weekdays",
    "reminder_days",
    "inactive_after_days",
    "regular_percent",
    "irregular_percent",
)
GST_PATTERN_LENGTH = 15


@dataclass(frozen=True)
class OpeningRule:
    effective_from: date
    closed_weekdays: tuple[int, ...]
    opens_at: time
    closes_at: time


def _gym(session: Session, gym_id: UUID, lock: bool = False) -> Gym:
    gym = session.get(Gym, gym_id, with_for_update=lock)
    if gym is None:
        raise not_found("gym")
    return gym


def describe_settings(gym: Gym) -> dict[str, Any]:
    return {
        field: getattr(gym, field)
        for field in (
            *EDITABLE,
            "code",
            "city",
            "state",
            "timezone",
            "status",
            "latitude",
            "longitude",
            "checkin_radius_m",
            "is_location_checkin_on",
            "location_outline",
            "version",
        )
    } | {"outline_max_points": get_settings().GYM_OUTLINE_MAX_POINTS}


def read_gym_settings(session: Session, gym_id: UUID) -> dict[str, Any]:
    return describe_settings(_gym(session, gym_id))


def _check(values: dict[str, Any]) -> None:
    closed = values.get("closed_weekdays")
    if closed is not None and (len(closed) >= 7 or any(d not in range(7) for d in closed)):
        raise AppError("invalid_closing_days", "The gym must be open at least one day.", 422, "closed_weekdays")
    reminders = values.get("reminder_days")
    if reminders is not None and (not reminders or any(d < 0 or d > 30 for d in reminders)):
        raise AppError("invalid_reminder_days", "Reminder days must be between 0 and 30.", 422, "reminder_days")
    if "inactive_after_days" in values and not 1 <= values["inactive_after_days"] <= 365:
        raise AppError("invalid_input", "Choose 1 to 365 days.", 422, "inactive_after_days")
    regular, irregular = values.get("regular_percent"), values.get("irregular_percent")
    if regular is not None and irregular is not None and not 0 < irregular < regular <= 100:
        raise AppError("invalid_limits", "Irregular must be below regular, and both 1 to 100.", 422, "regular_percent")
    if values.get("opens_at") and values.get("closes_at") and values["opens_at"] >= values["closes_at"]:
        raise AppError("invalid_hours", "Closing time must be after opening time.", 422, "closes_at")
    gst = values.get("gst_number")
    if gst and len(gst.strip()) != GST_PATTERN_LENGTH:
        raise AppError("invalid_gst", "A GST number has 15 characters.", 422, "gst_number")


def update_settings(
    session: Session, *, gym_id: UUID, actor_id: UUID, version: int, changes: dict[str, Any]
) -> dict[str, Any]:
    """Save the owner's settings. A stale `version` returns 409 with the newer values (B4).
    Opening-day changes apply from today, so past productivity rates stay as they were."""
    gym = _gym(session, gym_id, lock=True)
    if version != gym.version:
        raise conflict("stale_version", "Someone else changed these settings.", describe_settings(gym))
    changes = {k: v for k, v in changes.items() if k in EDITABLE}
    merged = {**describe_settings(gym), **changes}
    _check(merged)
    before = {k: getattr(gym, k) for k in changes}
    for key, value in changes.items():
        setattr(gym, key, value.strip() if isinstance(value, str) else value)
    gym.version += 1
    if {"opens_at", "closes_at", "closed_weekdays"} & changes.keys():
        record_opening_rule(session, gym)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="gym.settings_changed",
        entity="gym",
        entity_id=gym_id,
        before=before,
        after=changes,
    )
    refresh_setup_status(session, gym_id)
    return describe_settings(gym)


def record_opening_rule(session: Session, gym: Gym) -> None:
    """Store today's opening days and hours, replacing any change made earlier today."""
    today = clock.today_in(gym.timezone)
    statement = insert(GymOpeningRule).values(
        id=new_id(),
        gym_id=gym.id,
        effective_from=today,
        closed_weekdays=list(gym.closed_weekdays),
        opens_at=gym.opens_at,
        closes_at=gym.closes_at,
    )
    session.execute(
        statement.on_conflict_do_update(
            index_elements=["gym_id", "effective_from"],
            set_={
                "closed_weekdays": statement.excluded.closed_weekdays,
                "opens_at": statement.excluded.opens_at,
                "closes_at": statement.excluded.closes_at,
            },
        )
    )


def opening_rules(session: Session, gym_id: UUID) -> list[OpeningRule]:
    """Opening days and hours over time, oldest first, for productivity rates (B9)."""
    return [
        OpeningRule(r.effective_from, tuple(r.closed_weekdays), r.opens_at, r.closes_at)
        for r in session.scalars(
            select(GymOpeningRule).where(GymOpeningRule.gym_id == gym_id).order_by(GymOpeningRule.effective_from)
        )
    ]


def set_location(
    session: Session,
    *,
    gym_id: UUID,
    actor_id: UUID,
    latitude: float | None,
    longitude: float | None,
    radius_m: int,
    is_on: bool,
    outline: list[tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """ATT-19: the owner sets where the gym is, either as one position with a check-in
    distance around it, or as an outline of corners (3 to GYM_OUTLINE_MAX_POINTS) with that
    distance as the allowance outside it. The distance is 50 to 300 m: phones indoors are
    often tens of metres off. Location check-in can be switched off. This is the gym's own
    position, never a member's. An outline replaces the single position with its middle.
    Raises 422 invalid_radius, invalid_location or invalid_outline."""
    if not 50 <= radius_m <= 300:
        raise AppError("invalid_radius", "Choose between 50 and 300 metres.", 422, "checkin_radius_m")
    if outline is not None:
        settings = get_settings()
        problem = geo.outline_problem(
            outline,
            min_points=3,
            max_points=settings.GYM_OUTLINE_MAX_POINTS,
            max_span_m=settings.GYM_OUTLINE_MAX_SPAN_M,
        )
        if problem:
            details = {
                "problem": problem[0],
                "min_points": 3,
                "max_points": settings.GYM_OUTLINE_MAX_POINTS,
                "max_span_m": settings.GYM_OUTLINE_MAX_SPAN_M,
            }
            raise AppError("invalid_outline", problem[1], 422, "outline", details=details)
        latitude, longitude = geo.centre(outline)
    if (latitude is None) != (longitude is None) or (
        latitude is not None and longitude is not None and not (-90 <= latitude <= 90 and -180 <= longitude <= 180)
    ):
        raise AppError("invalid_location", "That location is not valid.", 422, "latitude")
    gym = _gym(session, gym_id, lock=True)
    gym.latitude, gym.longitude = latitude, longitude
    gym.location_outline = [list(corner) for corner in outline] if outline else None
    gym.checkin_radius_m, gym.is_location_checkin_on = radius_m, is_on
    gym.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="gym.location_changed",
        entity="gym",
        entity_id=gym_id,
        after={
            "radius_m": radius_m,
            "is_on": is_on,
            "is_set": latitude is not None,
            "outline_corners": len(outline) if outline else 0,
        },
    )
    return describe_settings(gym)


def setup_checklist(session: Session, gym_id: UUID, has_choosable_plan: bool) -> dict[str, Any]:
    """GYM-5: profile, billing and a first plan come before adding members."""
    gym = _gym(session, gym_id)
    steps = {
        "profile": bool(gym.address and gym.contact_number),
        "billing": bool(gym.receipt_name and gym.receipt_prefix),
        "plan": has_choosable_plan,
        "location": gym.latitude is not None,
    }
    return {
        "steps": steps,
        "can_add_members": steps["profile"] and steps["billing"] and steps["plan"],
        "is_complete": all(steps.values()),
    }


def refresh_setup_status(session: Session, gym_id: UUID) -> None:
    """Move a new gym from 'setup' to 'active' once members can be added."""
    from app.modules.plans import service as plans  # plans never imports gyms; local to avoid a cycle

    gym = _gym(session, gym_id)
    has_plan = bool(plans.list_plans(session, gym_id, include_unpriced=False))
    if gym.status == "setup" and setup_checklist(session, gym_id, has_plan)["can_add_members"]:
        gym.status = "active"
        gym.setup_completed_at = clock.now()


def require_members_allowed(session: Session, gym_id: UUID) -> None:
    gym = _gym(session, gym_id)
    if gym.status == "setup":
        raise AppError("setup_incomplete", "Finish the setup checklist before adding members.", 409)
