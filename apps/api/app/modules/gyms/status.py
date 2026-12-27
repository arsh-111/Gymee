"""GYM-6: the platform administrator pauses a gym (until a day, or until lifted) or removes
it. Either way its data is kept and its owner can still export it; nobody else at the gym
can use the app, and the worker stops messaging its members and asking for AutoPay debits.

Imported by other modules only through gyms/service.py.
"""

from datetime import date
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.db import set_scope
from app.core.errors import AppError, not_found
from app.modules.audit import service as audit
from app.modules.gyms.models import Gym

# Gyms the app does not serve: the worker leaves them alone.
OUT_OF_SERVICE = ("suspended", "closed")


def _locked_gym(session: Session, gym_id: UUID, actor_user_id: UUID | None) -> Gym:
    set_scope(session, gym_id=gym_id, user_id=actor_user_id, scope="platform")
    gym = session.get(Gym, gym_id, with_for_update=True)
    if gym is None:
        raise not_found("gym")
    return gym


def _record(
    session: Session, gym: Gym, actor_user_id: UUID | None, action: str, before: dict[str, Any], reason: str | None
) -> Gym:
    gym.version += 1
    audit.record(
        session,
        gym_id=gym.id,
        actor_user_id=actor_user_id,
        action=action,
        entity="gym",
        entity_id=gym.id,
        before=before,
        after={"status": gym.status, "until": gym.suspended_until.isoformat() if gym.suspended_until else None},
        reason=reason,
    )
    return gym


def _today_at(gym: Gym) -> date:
    return clock.now().astimezone(ZoneInfo(gym.timezone)).date()


def suspend_gym(
    session: Session, gym_id: UUID, actor_user_id: UUID, reason: str | None, until: date | None = None
) -> Gym:
    """Pause the gym, until the start of `until` (the gym's own date) or until reactivated.
    Pausing again changes the day. Raises 409 gym_closed for a removed gym, 422
    invalid_until for a day that is not after today."""
    gym = _locked_gym(session, gym_id, actor_user_id)
    if gym.status == "closed":
        raise AppError("gym_closed", "This gym was removed and cannot be paused.", 409)
    if until is not None and until <= _today_at(gym):
        raise AppError("invalid_until", "Choose a day after today.", 422, "until")
    before = {"status": gym.status, "until": gym.suspended_until.isoformat() if gym.suspended_until else None}
    if gym.status != "suspended":
        gym.suspended_at = clock.now()
    gym.status, gym.suspended_until = "suspended", until
    return _record(session, gym, actor_user_id, "gym.suspended", before, reason)


def _lift(session: Session, gym: Gym, actor_user_id: UUID | None, reason: str | None) -> Gym:
    before = {"status": gym.status, "until": gym.suspended_until.isoformat() if gym.suspended_until else None}
    gym.status = "active" if gym.setup_completed_at else "setup"
    gym.suspended_at, gym.suspended_until = None, None
    return _record(session, gym, actor_user_id, "gym.active", before, reason)


def reactivate_gym(session: Session, gym_id: UUID, actor_user_id: UUID) -> Gym:
    """Lift a pause now. Raises 409 gym_closed for a removed gym: removal is final."""
    gym = _locked_gym(session, gym_id, actor_user_id)
    if gym.status == "closed":
        raise AppError("gym_closed", "This gym was removed and cannot be reactivated.", 409)
    return _lift(session, gym, actor_user_id, None)


def close_gym(session: Session, gym_id: UUID, actor_user_id: UUID, reason: str | None) -> Gym:
    """Remove the gym from the app for good. Nothing is deleted: payments must be kept
    (rule 3) and the owner can still export them. Repeating it changes nothing."""
    gym = _locked_gym(session, gym_id, actor_user_id)
    if gym.status == "closed":
        return gym
    before = {"status": gym.status, "until": gym.suspended_until.isoformat() if gym.suspended_until else None}
    gym.status, gym.closed_at, gym.suspended_until = "closed", clock.now(), None
    return _record(session, gym, actor_user_id, "gym.closed", before, reason)


def resume_ended_pauses(session: Session) -> int:
    """Worker: lift every pause whose day has come in the gym's own time zone. Safe to
    repeat. Returns how many gyms came back."""
    rows = session.execute(
        text("SELECT id FROM platform_gyms() WHERE status = 'suspended' AND suspended_until IS NOT NULL")
    ).scalars()
    count = 0
    for gym_id in [UUID(str(r)) for r in rows]:
        gym = _locked_gym(session, gym_id, None)
        if gym.status == "suspended" and gym.suspended_until and gym.suspended_until <= _today_at(gym):
            _lift(session, gym, None, "The pause ended.")
            count += 1
    return count


def gym_ids_in_service(session: Session) -> list[UUID]:
    """Every gym the worker should act for: not paused, not removed. platform_gyms() is
    SECURITY DEFINER, so the worker may list gyms without a gym scope."""
    rows = session.execute(text("SELECT id, status FROM platform_gyms()")).all()
    return [UUID(str(r.id)) for r in rows if r.status not in OUT_OF_SERVICE]
