"""Builders for tests. They call the real services, so tests exercise real rules."""

import itertools
from dataclasses import dataclass
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import update

from app import worker
from app.core.context import ACCESS_COOKIE
from app.core.db import acting_as_user, scoped_session, set_scope
from app.core.settings import get_settings
from app.integrations.messaging import read_dev_inbox
from app.main import app
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.identity.models import User

_numbers = itertools.count(9000000001)


def next_mobile() -> str:
    return f"+91{next(_numbers)}"


def client(user_id: UUID | None = None, gym_id: UUID | None = None) -> TestClient:
    """A test client, signed in as `user_id` when given, acting in `gym_id`."""
    c = TestClient(app, headers={"X-Requested-With": "gymee"})
    if user_id is not None:
        with scoped_session(user_id=user_id) as session:
            tokens = identity.start_session(session, user_id)
        c.cookies.set(ACCESS_COOKIE, tokens.access)
    if gym_id is not None:
        c.headers["X-Gym-Id"] = str(gym_id)
    return c


def make_user(
    name: str = "Test Person",
    mobile: str | None = None,
    password: str | None = None,
    platform_admin: bool = False,
) -> UUID:
    with scoped_session() as session:
        user_id = identity.create_user(session, mobile=mobile or next_mobile(), name=name, password=password)
        if platform_admin:
            with acting_as_user(session, user_id):
                session.execute(update(User).where(User.id == user_id).values(is_platform_admin=True))
    return user_id


def user_mobile(user_id: UUID) -> str:
    with scoped_session(user_id=user_id) as session:
        return identity.get_user(session, user_id).mobile


@dataclass
class GymWorld:
    gym_id: UUID
    owner_id: UUID
    front_desk_id: UUID


def make_gym(code: str = "ironhouse-pune", name: str = "Iron House Gym") -> GymWorld:
    """A registered gym with an owner and a front desk person, both with passwords."""
    owner_id = make_user(f"{name} Owner", password="owner-pass-1")
    desk_id = make_user(f"{name} Desk", password="desk-pass-1")
    with scoped_session(scope="platform") as session:
        result = gyms.register_gym(
            session,
            code=code,
            name=name,
            city="Pune",
            state="Maharashtra",
            owner_name=f"{name} Owner",
            owner_mobile=user_mobile(owner_id),
            actor_user_id=None,
        )
        set_scope(session, gym_id=result.gym_id)
        gyms.grant_role(
            session,
            gym_id=result.gym_id,
            user_id=owner_id,
            role="owner",
            name="Owner",
            mobile=user_mobile(owner_id),
        )
        gyms.grant_role(
            session,
            gym_id=result.gym_id,
            user_id=desk_id,
            role="front_desk",
            name="Desk",
            mobile=user_mobile(desk_id),
        )
    return GymWorld(gym_id=result.gym_id, owner_id=owner_id, front_desk_id=desk_id)


def add_role(gym_id: UUID, user_id: UUID, role: str) -> None:
    with scoped_session(gym_id=gym_id) as session:
        gyms.grant_role(
            session,
            gym_id=gym_id,
            user_id=user_id,
            role=role,
            name="Someone",
            mobile=user_mobile(user_id),
        )


def deliver_messages() -> list[dict[str, object]]:
    """Run queued jobs, as the worker would, and return the fake inbox newest first."""
    while worker.run_waiting_jobs():
        pass
    return read_dev_inbox(get_settings().DEV_INBOX_PATH, limit=1000)


def latest_code(mobile: str) -> str:
    for message in deliver_messages():
        if message["to"] == mobile and message["template"] == "login_code":
            params = message["params"]
            assert isinstance(params, dict)
            return str(params["code"])
    raise AssertionError(f"no code sent to {mobile}")


def latest_link(mobile: str) -> str:
    for message in deliver_messages():
        params = message["params"]
        if message["to"] == mobile and isinstance(params, dict) and "link" in params:
            return str(params["link"])
    raise AssertionError(f"no link sent to {mobile}")
