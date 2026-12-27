"""Who is calling, and for which gym (AUTH-3, B4).

Every endpoint takes one of these dependencies. The gym always comes from the signed-in
person's own roles. A gym id sent by the browser (`X-Gym-Id`) is only a request to switch
between gyms they belong to, and is checked here.
"""

import ipaddress
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import new_session, set_scope
from app.core.errors import AppError, forbidden, not_found
from app.core.security import keyed_hash, read_access_token
from app.core.settings import get_settings

ACCESS_COOKIE = "access_token"
GYM_HEADER = "x-gym-id"

GymRole = str  # 'owner' | 'front_desk' | 'trainer' | 'member'
STAFF_ROLES = ("owner", "front_desk")


def client_ip(request: Request) -> str:
    """The caller's address, for request limits (B11).

    X-Forwarded-For is believed only from a proxy on our private network, and only the entry
    a proxy wrote: the web app passes on a header the caller sent (adding its own entry only
    when there is none), so the first entry can be anything the caller likes. The caller is
    the entry FORWARDED_FOR_HOPS from the end, written by the nearest proxy that adds one.
    """
    peer = request.client.host if request.client else "unknown"
    try:
        is_trusted_proxy = ipaddress.ip_address(peer).is_private or ipaddress.ip_address(peer).is_loopback
    except ValueError:
        is_trusted_proxy = False
    header = ",".join(request.headers.getlist("x-forwarded-for"))
    entries = [entry.strip() for entry in header.split(",") if entry.strip()]
    if not is_trusted_proxy or not entries:
        return peer
    return entries[max(len(entries) - get_settings().FORWARDED_FOR_HOPS, 0)]


def db_session() -> Iterator[Session]:
    """One transaction per request: committed when the endpoint returns, rolled back
    when it raises."""
    session = new_session()
    try:
        with session.begin():
            yield session
    finally:
        session.close()


# scope="function" commits before the answer is sent. The default ("request") commits
# after it: a client reading straight after a success could miss its own write, and a
# failed commit would follow a success already sent. Responses never read the session
# afterwards (no relationships, expire_on_commit=False, nothing streamed).
DbSession = Annotated[Session, Depends(db_session, scope="function")]


@dataclass(frozen=True)
class UserContext:
    session: Session
    user_id: UUID
    session_id: UUID
    name: str
    is_platform_admin: bool
    is_exercise_reviewer: bool


@dataclass(frozen=True)
class GymContext:
    session: Session
    user_id: UUID
    session_id: UUID
    name: str
    gym_id: UUID
    gym_status: str
    timezone: str
    roles: frozenset[GymRole]

    def has(self, *roles: GymRole) -> bool:
        return bool(self.roles.intersection(roles))

    @property
    def is_staff(self) -> bool:
        return self.has(*STAFF_ROLES)


def _token_from(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:]
    return request.cookies.get(ACCESS_COOKIE)


def _load_user(request: Request, session: Session) -> UserContext | None:
    token = _token_from(request)
    parsed = read_access_token(token) if token else None
    if parsed is None:
        return None
    user_id, session_id = parsed
    set_scope(session, user_id=user_id)
    # AUTH-5: checking the session on each request makes "sign out everywhere" immediate.
    row = session.execute(
        text(
            "SELECT u.name, u.is_platform_admin, u.is_exercise_reviewer FROM sessions s"
            " JOIN users u ON u.id = s.user_id"
            " WHERE s.id = :sid AND s.revoked_at IS NULL AND u.deleted_at IS NULL"
        ),
        {"sid": session_id},
    ).one_or_none()
    if row is None:
        return None
    return UserContext(
        session=session,
        user_id=user_id,
        session_id=session_id,
        name=row.name,
        is_platform_admin=row.is_platform_admin,
        is_exercise_reviewer=row.is_exercise_reviewer,
    )


def optional_user(request: Request, session: DbSession) -> UserContext | None:
    return _load_user(request, session)


def require_user(request: Request, session: DbSession) -> UserContext:
    user = _load_user(request, session)
    if user is None:
        raise AppError("not_signed_in", "Please sign in.", 401)
    return user


CurrentUser = Annotated[UserContext, Depends(require_user)]


def require_platform_admin(user: CurrentUser) -> UserContext:
    if not user.is_platform_admin:
        raise forbidden()
    set_scope(user.session, user_id=user.user_id, scope="platform")
    return user


PlatformAdmin = Annotated[UserContext, Depends(require_platform_admin)]


def require_reviewer(user: CurrentUser) -> UserContext:
    """EXL-8: only a qualified trainer marked as a reviewer approves library items."""
    if not user.is_exercise_reviewer:
        raise forbidden()
    set_scope(user.session, user_id=user.user_id, scope="reviewer")
    return user


Reviewer = Annotated[UserContext, Depends(require_reviewer)]


def require_library_staff(user: CurrentUser) -> UserContext:
    """EXL-8, EXL-9: the platform administrator and reviewers see waiting library items."""
    if user.is_platform_admin:
        set_scope(user.session, user_id=user.user_id, scope="platform")
    elif user.is_exercise_reviewer:
        set_scope(user.session, user_id=user.user_id, scope="reviewer")
    else:
        raise forbidden()
    return user


LibraryStaff = Annotated[UserContext, Depends(require_library_staff)]


def _requested_gym(request: Request) -> UUID | None:
    raw = request.headers.get(GYM_HEADER)
    if not raw:
        return None
    try:
        return UUID(raw)
    except ValueError as exc:
        raise not_found("gym") from exc


def resolve_gym(user: UserContext, requested: UUID | None) -> GymContext | None:
    """The gym this person acts in, with their roles there; None if they have none."""
    row = user.session.execute(
        text(
            "SELECT g.id, g.status, g.timezone, array_agg(r.role) AS roles"
            " FROM gym_roles r JOIN gyms g ON g.id = r.gym_id"
            " WHERE r.user_id = :uid AND r.revoked_at IS NULL"
            " AND (cast(:gid as uuid) IS NULL OR r.gym_id = :gid)"
            " GROUP BY g.id, g.status, g.timezone ORDER BY min(r.created_at) LIMIT 1"
        ),
        {"uid": user.user_id, "gid": requested},
    ).one_or_none()
    if row is None:
        return None
    set_scope(user.session, gym_id=row.id, user_id=user.user_id)
    return GymContext(
        session=user.session,
        user_id=user.user_id,
        session_id=user.session_id,
        name=user.name,
        gym_id=row.id,
        gym_status=row.status,
        timezone=row.timezone,
        roles=frozenset(row.roles),
    )


def refuse_out_of_service(gym_status: str) -> None:
    """GYM-6: raise 403 gym_suspended for a paused gym, gym_closed for a removed one."""
    if gym_status == "suspended":
        raise AppError("gym_suspended", "This gym is paused. Contact support.", 403)
    if gym_status == "closed":
        raise AppError("gym_closed", "This gym no longer uses the app.", 403)


def require_gym(*allowed: GymRole, allow_suspended: bool = False) -> Callable[[Request, UserContext], GymContext]:
    """Dependency factory: the caller must hold one of `allowed` roles in the gym."""

    def dependency(request: Request, user: CurrentUser) -> GymContext:
        requested = _requested_gym(request)
        gym = resolve_gym(user, requested)
        if gym is None:
            # USR-7: gym features exist only while the person belongs to a gym.
            if requested is not None:
                raise not_found("gym")
            raise AppError("no_gym", "Join a gym to use this.", 403)
        if not gym.has(*allowed):
            raise forbidden()
        # GYM-6: a paused or removed gym keeps its data; only what is explicitly allowed works.
        if not allow_suspended:
            refuse_out_of_service(gym.gym_status)
        return gym

    return dependency


OwnerOnly = Annotated[GymContext, Depends(require_gym("owner"))]
# GYM-6: the owner can still take their data away while the gym is paused or removed.
OwnerEvenOutOfService = Annotated[GymContext, Depends(require_gym("owner", allow_suspended=True))]
Staff = Annotated[GymContext, Depends(require_gym("owner", "front_desk"))]
AnyGymRole = Annotated[GymContext, Depends(require_gym("owner", "front_desk", "trainer", "member"))]
MemberOnly = Annotated[GymContext, Depends(require_gym("member"))]
TrainerOnly = Annotated[GymContext, Depends(require_gym("trainer"))]
TrainerOrMember = Annotated[GymContext, Depends(require_gym("trainer", "member"))]


DEVICE_SCHEME = "device "


@dataclass(frozen=True)
class DeviceContext:
    session: Session
    device_id: UUID
    gym_id: UUID
    name: str
    timezone: str


def require_device(request: Request, session: DbSession) -> DeviceContext:
    """AUTH-6: an entrance device signs in with `Authorization: Device <token>` and can
    only sync members and upload scans. A cancelled device gets 403 device_cancelled,
    which tells it to erase its member list (ATT-14)."""
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith(DEVICE_SCHEME):
        raise AppError("not_signed_in", "This device is not set up.", 401)
    row = session.execute(
        text("SELECT * FROM device_for_token(:hash)"), {"hash": keyed_hash(auth[len(DEVICE_SCHEME) :].strip())}
    ).one_or_none()
    if row is None:
        raise AppError("not_signed_in", "This device is not set up.", 401)
    if row.status == "cancelled":
        raise AppError("device_cancelled", "This device was cancelled by the owner.", 403)
    refuse_out_of_service(row.gym_status)
    set_scope(session, gym_id=row.gym_id, scope="device")
    return DeviceContext(session=session, device_id=row.id, gym_id=row.gym_id, name=row.name, timezone=row.timezone)


DeviceOnly = Annotated[DeviceContext, Depends(require_device)]
