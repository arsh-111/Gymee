"""GYM-6: the platform administrator pauses a gym (until a day, or until lifted) or removes it."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest

from app.core.clock import clock
from app.core.db import scoped_session
from app.modules.gyms import service as gyms
from app.modules.reminders import jobs as reminder_jobs
from tests.factories import client, finish_setup, make_gym, make_user

TODAY = date(2026, 12, 23)


@pytest.fixture(autouse=True)
def _morning_in_india() -> None:
    clock.freeze(datetime(2026, 12, 23, 5, 0, tzinfo=UTC))  # 10:30 in India


def _admin() -> UUID:
    return make_user("Platform admin", platform_admin=True)


def _pause(admin_id: UUID, gym_id: UUID, until: date | None = None, reason: str = "Platform fee unpaid"):
    body = {"reason": reason, "until": until.isoformat() if until else None}
    return client(admin_id).post(f"/api/v1/platform/gyms/{gym_id}/suspend", json=body)


def test_a_paused_gym_blocks_owner_staff_and_members_until_the_day_it_ends() -> None:
    world = make_gym()
    finish_setup(world)
    admin = _admin()
    paused = _pause(admin, world.gym_id, until=TODAY + timedelta(days=3))
    assert paused.json() == {"gym_id": str(world.gym_id), "status": "suspended", "suspended_until": "2026-12-26"}
    for person in (world.owner_id, world.front_desk_id):
        refused = client(person).get("/api/v1/members")
        assert refused.status_code == 403 and refused.json()["code"] == "gym_suspended"
    listed = next(g for g in client(admin).get("/api/v1/platform/gyms").json() if g["id"] == str(world.gym_id))
    assert listed["suspended_until"] == "2026-12-26"

    clock.freeze(datetime(2026, 12, 25, 18, 0, tzinfo=UTC))  # 23:30 on the 25th in India
    with scoped_session() as session:
        assert gyms.resume_ended_pauses(session) == 0, "still the 25th at the gym"
    clock.freeze(datetime(2026, 12, 25, 18, 45, tzinfo=UTC))  # 00:15 on the 26th in India
    with scoped_session() as session:
        assert gyms.resume_ended_pauses(session) == 1
    assert client(world.owner_id).get("/api/v1/members").status_code == 200


def test_a_pause_without_a_day_lasts_until_the_administrator_lifts_it() -> None:
    world = make_gym()
    admin = _admin()
    assert _pause(admin, world.gym_id).json()["suspended_until"] is None
    clock.freeze(datetime(2027, 6, 1, 5, 0, tzinfo=UTC))
    with scoped_session() as session:
        assert gyms.resume_ended_pauses(session) == 0
    assert client(admin).post(f"/api/v1/platform/gyms/{world.gym_id}/reactivate").json()["status"] == "setup"


def test_a_pause_must_end_after_today() -> None:
    world = make_gym()
    refused = _pause(_admin(), world.gym_id, until=TODAY)
    assert refused.status_code == 422 and refused.json()["code"] == "invalid_until"


def test_the_owner_can_still_export_payments_while_paused() -> None:
    world = make_gym()
    _pause(_admin(), world.gym_id)
    exported = client(world.owner_id).get("/api/v1/payments/export", params={"from": "2026-12-01", "to": "2026-12-31"})
    assert exported.status_code == 200
    desk = client(world.front_desk_id).get("/api/v1/payments/export", params={"from": "2026-12-01", "to": "2026-12-31"})
    assert desk.status_code == 403


def test_the_worker_leaves_paused_and_removed_gyms_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    serving, paused, removed = make_gym("serving-gym"), make_gym("paused-gym"), make_gym("removed-gym")
    admin = _admin()
    _pause(admin, paused.gym_id)
    client(admin).post(f"/api/v1/platform/gyms/{removed.gym_id}/remove", json={"reason": "Left the platform"})
    reached: list[UUID] = []
    monkeypatch.setattr(reminder_jobs.reminders, "send_due_reminders", reached.append)
    reminder_jobs.send_due()
    assert reached == [serving.gym_id]


def test_a_removed_gym_is_closed_for_good_and_keeps_its_data() -> None:
    world = make_gym()
    admin = _admin()
    removed = client(admin).post(f"/api/v1/platform/gyms/{world.gym_id}/remove", json={"reason": "Never paid"})
    assert removed.json()["status"] == "closed"
    again = client(admin).post(f"/api/v1/platform/gyms/{world.gym_id}/remove", json={"reason": "Never paid"})
    assert again.status_code == 200 and again.json()["status"] == "closed"
    refused = client(world.owner_id).get("/api/v1/members")
    assert refused.status_code == 403 and refused.json()["code"] == "gym_closed"
    assert client(admin).post(f"/api/v1/platform/gyms/{world.gym_id}/reactivate").json()["code"] == "gym_closed"
    assert _pause(admin, world.gym_id).json()["code"] == "gym_closed"
    exported = client(world.owner_id).get("/api/v1/payments/export", params={"from": "2026-12-01", "to": "2026-12-31"})
    assert exported.status_code == 200


def test_only_the_platform_administrator_pauses_or_removes_a_gym() -> None:
    world = make_gym()
    assert _pause(world.owner_id, world.gym_id).status_code == 403
    assert client(world.owner_id).post(f"/api/v1/platform/gyms/{world.gym_id}/remove", json={}).status_code == 403
