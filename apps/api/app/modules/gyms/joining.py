"""Gym codes and join requests (USR-3 to USR-6). Other modules use these through service.py.

The member records a request turns into belong to the members module, which runs the
approval; this file only keeps the requests and the code.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.ids import new_id
from app.core.settings import get_settings
from app.modules.audit import service as audit
from app.modules.gyms import rules
from app.modules.gyms.models import Gym, JoinRequest

ROUTES = ("code", "link")


@dataclass(frozen=True)
class CodedGym:
    """What a person may see of a gym before joining: its name and city only (USR-3)."""

    id: UUID
    name: str
    city: str
    state: str


def gym_for_code(session: Session, *, user_id: UUID, raw_code: str) -> CodedGym:
    """USR-3, USR-5, USR-6: the gym using this code now. A replaced or switched-off code
    finds nothing. After JOIN_CODE_MAX_TRIES wrong codes within JOIN_CODE_WAIT_MINUTES the
    person must wait. Raises 404 join_code_unknown, or 429 too_many_attempts."""
    settings = get_settings()
    window = timedelta(minutes=settings.JOIN_CODE_WAIT_MINUTES)
    key = str(user_id)
    if rate_limit.count("join_code", key, window) >= settings.JOIN_CODE_MAX_TRIES:
        raise AppError("too_many_attempts", "Too many wrong codes. Please wait and try again.", 429, "code")
    code = rules.normalise_join_code(raw_code)
    row = session.execute(text("SELECT * FROM gym_for_join_code(:c)"), {"c": code}).one_or_none() if code else None
    if row is None:
        # Counted in its own transaction, so the try stays counted although this request fails.
        rate_limit.hit("join_code", key, settings.JOIN_CODE_MAX_TRIES, window)
        raise AppError("join_code_unknown", "No gym uses this code. Check it with your gym.", 404, "code")
    return CodedGym(id=row.id, name=row.name, city=row.city, state=row.state)


def _open_request(session: Session, gym_id: UUID, user_id: UUID) -> JoinRequest | None:
    return session.scalars(
        select(JoinRequest).where(
            JoinRequest.gym_id == gym_id, JoinRequest.user_id == user_id, JoinRequest.status == "open"
        )
    ).first()


def create_join_request(
    session: Session,
    *,
    gym_id: UUID,
    user_id: UUID,
    route: str,
    name: str,
    mobile: str,
    date_of_birth: date | None,
) -> JoinRequest:
    """USR-3, USR-4: one open request per person and gym, open for JOIN_REQUEST_DAYS.
    Sending it again returns the open one unchanged (rule 4)."""
    if route not in ROUTES:
        raise AppError("invalid_input", "Unknown route.", 422, "route")
    now = clock.now()
    # An open request past its date no longer counts, so the person can send a new one.
    session.execute(
        update(JoinRequest)
        .where(
            JoinRequest.gym_id == gym_id,
            JoinRequest.user_id == user_id,
            JoinRequest.status == "open",
            JoinRequest.expires_at <= now,
        )
        .values(status="expired")
    )
    existing = _open_request(session, gym_id, user_id)
    if existing:
        return existing
    request = JoinRequest(
        id=new_id(),
        gym_id=gym_id,
        user_id=user_id,
        route=route,
        name=name,
        mobile=mobile,
        date_of_birth=date_of_birth,
        status="open",
        expires_at=now + timedelta(days=get_settings().JOIN_REQUEST_DAYS),
        created_at=now,
    )
    try:
        # Two taps at once: the database keeps one open request; the second reads it.
        with session.begin_nested():
            session.add(request)
            session.flush()
    except IntegrityError:
        same = _open_request(session, gym_id, user_id)
        if same is None:
            raise
        return same
    return request


def list_open_requests(session: Session, gym_id: UUID) -> list[JoinRequest]:
    """USR-4: what the owner decides on, oldest first. Expired ones are left out."""
    return list(
        session.scalars(
            select(JoinRequest)
            .where(
                JoinRequest.gym_id == gym_id,
                JoinRequest.status == "open",
                JoinRequest.expires_at > clock.now(),
            )
            .order_by(JoinRequest.created_at)
        )
    )


def open_request_to_decide(session: Session, gym_id: UUID, request_id: UUID) -> JoinRequest:
    """The request, locked, if the owner can still decide it. Raises 404 for another gym's
    request, 409 request_decided once decided, 410 request_expired after its date."""
    request = session.get(JoinRequest, request_id, with_for_update=True)
    if request is None or request.gym_id != gym_id:
        raise not_found("join request")
    state = rules.request_state(request.status, request.expires_at, clock.now())
    if state == "expired":
        raise AppError("request_expired", "This request has expired.", 410)
    if state != "open":
        raise conflict("request_decided", "This request has already been decided.", {"status": state})
    return request


def record_decision(
    session: Session, request: JoinRequest, *, status: str, actor_id: UUID, member_id: UUID | None = None
) -> None:
    request.status = status
    request.decided_by, request.decided_at = actor_id, clock.now()
    request.member_id = member_id
    audit.record(
        session,
        gym_id=request.gym_id,
        actor_user_id=actor_id,
        action=f"join_request.{status}",
        entity="join_request",
        entity_id=request.id,
        after={"member_id": str(member_id) if member_id else None},
    )


def decline_join_request(session: Session, *, gym_id: UUID, actor_id: UUID, request_id: UUID) -> None:
    """USR-4: the owner declines. The person sees it declined and may ask again."""
    request = open_request_to_decide(session, gym_id, request_id)
    record_decision(session, request, status="declined", actor_id=actor_id)


def cancel_own_request(session: Session, *, user_id: UUID, request_id: UUID) -> None:
    """The person takes back an open request. Another person's request is 404."""
    request = session.get(JoinRequest, request_id, with_for_update=True)
    if request is None or request.user_id != user_id:
        raise not_found("join request")
    if request.status == "open":
        request.status = "cancelled"


def own_join_requests(session: Session) -> list[dict[str, Any]]:
    """The signed-in person's recent requests, with each gym's name and city."""
    now = clock.now()
    return [
        {
            "id": row.id,
            "gym_id": row.gym_id,
            "gym_name": row.gym_name,
            "gym_city": row.gym_city,
            "status": rules.request_state(row.status, row.expires_at, now),
            "created_at": row.created_at,
            "expires_at": row.expires_at,
            "decided_at": row.decided_at,
        }
        for row in session.execute(text("SELECT * FROM own_join_requests()"))
    ]


def erase_own_requests(session: Session, user_id: UUID) -> None:
    """Account deletion: the person's requests hold what they shared, so they go."""
    session.execute(delete(JoinRequest).where(JoinRequest.user_id == user_id))


# --- The gym's code (USR-5) ---------------------------------------------------------


def join_link(code: str) -> str:
    return f"{get_settings().APP_BASE_URL.rstrip('/')}/join?code={code}"


def join_code_view(session: Session, gym_id: UUID) -> dict[str, Any]:
    gym = _gym(session, gym_id)
    code = gym.join_code or ""
    return {"code": code, "is_on": gym.is_join_code_on, "link": join_link(code)}


def _gym(session: Session, gym_id: UUID, *, lock: bool = False) -> Gym:
    gym = session.get(Gym, gym_id, with_for_update=lock)
    if gym is None:
        raise not_found("gym")
    return gym


def replace_join_code(session: Session, *, gym_id: UUID, actor_id: UUID) -> dict[str, Any]:
    """USR-5: a new code; the old one stops working at once. Open requests stay open."""
    gym = _gym(session, gym_id, lock=True)
    old = gym.join_code
    for _ in range(5):
        # Codes are random; on the rare clash with another gym's code, draw again.
        try:
            with session.begin_nested():
                gym.join_code = rules.new_join_code()
                session.flush()
            break
        except IntegrityError:
            continue
    else:
        raise AppError("server_error", "Could not make a new code. Try again.", 503)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="join_code.replaced",
        entity="gym",
        entity_id=gym_id,
        before={"code": old},
        after={"code": gym.join_code},
    )
    return join_code_view(session, gym_id)


def set_join_code_on(session: Session, *, gym_id: UUID, actor_id: UUID, is_on: bool) -> dict[str, Any]:
    """USR-5: switch the code off (nobody can use it) or on again."""
    gym = _gym(session, gym_id, lock=True)
    if gym.is_join_code_on != is_on:
        gym.is_join_code_on = is_on
        audit.record(
            session,
            gym_id=gym_id,
            actor_user_id=actor_id,
            action="join_code.switched_on" if is_on else "join_code.switched_off",
            entity="gym",
            entity_id=gym_id,
        )
    return join_code_view(session, gym_id)
