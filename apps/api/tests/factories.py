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
from app.modules.training import exercises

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
    reviewer: bool = False,
) -> UUID:
    with scoped_session() as session:
        user_id = identity.create_user(session, mobile=mobile or next_mobile(), name=name, password=password)
        flags = {"is_platform_admin": platform_admin, "is_exercise_reviewer": reviewer}
        if platform_admin or reviewer:
            with acting_as_user(session, user_id):
                session.execute(update(User).where(User.id == user_id).values(**flags))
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


SETUP_DETAILS = {
    "address": "12 MG Road",
    "contact_number": "+919811111111",
    "receipt_name": "Iron House Fitness",
    "receipt_prefix": "IH",
}


def finish_setup(world: GymWorld) -> None:
    """Fill the GYM-5 checklist so members can be added. Default plans include 3 months."""
    c = client(world.owner_id)
    version = c.get("/api/v1/gym/settings").json()["version"]
    response = c.put("/api/v1/gym/settings", json={"version": version, **SETUP_DETAILS})
    assert response.status_code == 200, response.text


def plan_id_for(world: GymWorld, months: int) -> str:
    plans = client(world.owner_id).get("/api/v1/plans").json()
    return str(next(p["id"] for p in plans if p["length_months"] == months))


def add_member(
    world: GymWorld,
    name: str = "Rahul Patil",
    mobile: str | None = None,
    starts_on: str = "2026-12-23",
    months: int = 3,
) -> dict[str, object]:
    body = {
        "name": name,
        "mobile": mobile or next_mobile(),
        "plan_id": plan_id_for(world, months),
        "starts_on": starts_on,
    }
    response = client(world.front_desk_id).post("/api/v1/members", json=body)
    assert response.status_code == 201, response.text
    result: dict[str, object] = response.json()
    return result


def today_iso() -> str:
    from app.core.clock import clock

    return clock.today_in("Asia/Kolkata").isoformat()


def pay(
    world: GymWorld,
    member_id: object,
    amount_paise: int = 250_000,
    *,
    as_owner: bool = False,
    key: str | None = None,
    expect: int = 201,
    **extra: object,
) -> dict[str, object]:
    """Record a payment through the API, as front desk unless `as_owner`."""
    import uuid

    body = {
        "member_id": str(member_id),
        "amount_paise": amount_paise,
        "method": "cash",
        "paid_on": today_iso(),
        **extra,
    }
    c = client(world.owner_id if as_owner else world.front_desk_id)
    response = c.post("/api/v1/payments", json=body, headers={"Idempotency-Key": key or str(uuid.uuid4())})
    assert response.status_code == expect, response.text
    result: dict[str, object] = response.json()
    return result


def load_library(*, approve: bool = True) -> UUID:
    """Store the shipped exercise library, approved by a new reviewer unless told not to.
    Returns the reviewer's id."""
    reviewer = make_user("Library Reviewer", reviewer=True)
    with scoped_session(scope="platform") as session:
        exercises.load_library(session)
    if approve:
        with scoped_session(user_id=reviewer, scope="reviewer") as session:
            waiting = exercises.review_list(session)
            for entry in waiting["exercises"]:
                exercises.approve_exercise(session, slug=entry["slug"], reviewer_id=reviewer)
            for template in waiting["templates"]:
                exercises.approve_template(session, slug=template["slug"], reviewer_id=reviewer)
    return reviewer
