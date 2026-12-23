"""Phase 5: location check-in, front desk check-in, undo, corrections, visit history and
the productivity rate (ATT-3, ATT-4, ATT-6, ATT-9, ATT-15 to ATT-20, B9)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text, update
from sqlalchemy.exc import DBAPIError

from app.core.clock import clock
from app.core.db import acting_as_user, scoped_session
from app.modules.identity.models import User
from app.modules.members import service as members
from app.modules.members.models import Member
from tests.conftest import OWNER_URL
from tests.factories import GymWorld, add_member, add_role, client, finish_setup, make_gym, make_user, pay

IST = ZoneInfo("Asia/Kolkata")
GYM_LAT, GYM_LON = 18.5204300, 73.8567400
# About 20 metres from the gym, with digits found nowhere else, so a search can prove
# they were never stored or logged (ATT-20).
NEAR = {"latitude": 18.5205123, "longitude": 73.8568456, "accuracy_m": 20}
FAR = {"latitude": GYM_LAT + 0.0045, "longitude": GYM_LON, "accuracy_m": 20}  # About 500 m north.
WEDNESDAY = date(2026, 12, 23)


def at(day: date, hour: int, minute: int = 0) -> None:
    clock.freeze(datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST).astimezone(UTC))


def located_gym() -> GymWorld:
    """A ready gym whose location is set, on a Wednesday morning in India."""
    at(WEDNESDAY, 10)
    gym = make_gym()
    finish_setup(gym)
    body = {"latitude": GYM_LAT, "longitude": GYM_LON, "checkin_radius_m": 100, "is_location_checkin_on": True}
    assert client(gym.owner_id).put("/api/v1/gym/location", json=body).status_code == 200
    return gym


def member_account(
    gym: GymWorld, *, birth: date = date(1995, 4, 12), consent: bool = True, starts_on: date = WEDNESDAY
) -> tuple[UUID, UUID]:
    """A paid member with their own account. Returns (member_id, user_id)."""
    member = add_member(gym, starts_on=starts_on.isoformat())
    pay(gym, member["id"])
    member_id, user_id = UUID(str(member["id"])), make_user("Rahul Patil")
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=member_id, user_id=user_id)
        session.execute(update(Member).where(Member.id == member_id).values(date_of_birth=birth))
    add_role(gym.gym_id, user_id, "member")
    if consent:
        response = as_member(gym, user_id).put("/api/v1/me/consents/location", json={"is_given": True})
        assert response.status_code == 204, response.text
    return member_id, user_id


def as_member(gym: GymWorld, user_id: UUID) -> TestClient:
    return client(user_id, gym.gym_id)


def open_app(gym: GymWorld, user_id: UUID, reading: dict[str, float] | None = None) -> dict[str, Any]:
    """What the app does when the member opens it: one reading, one request."""
    response = as_member(gym, user_id).post(
        "/api/v1/visits/location", json=reading or NEAR, headers={"Idempotency-Key": str(uuid.uuid4())}
    )
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def check_in_by_desk(gym: GymWorld, member_id: UUID, key: str | None = None) -> Any:
    return client(gym.front_desk_id).post(
        "/api/v1/visits/manual",
        json={"member_id": str(member_id)},
        headers={"Idempotency-Key": key or str(uuid.uuid4())},
    )


def visits_of(gym: GymWorld, member_id: UUID) -> dict[str, Any]:
    result: dict[str, Any] = client(gym.front_desk_id).get(f"/api/v1/members/{member_id}/visits").json()
    return result


def counted(gym: GymWorld, member_id: UUID) -> list[dict[str, Any]]:
    return [v for v in visits_of(gym, member_id)["visits"] if v["is_counted"]]


def test_a_member_who_opens_the_app_at_the_gym_is_checked_in_without_another_tap() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym)
    result = open_app(gym, user_id)
    assert result["result"] == "checked_in"
    assert result["visit"]["method"] == "location" and result["visit"]["member_status"] == "active"
    assert [v["visit_on"] for v in counted(gym, member_id)] == [WEDNESDAY.isoformat()]
    today = as_member(gym, user_id).get("/api/v1/me/visits").json()
    assert today["visit_days"] == [WEDNESDAY.isoformat()] and today["today"]["is_counted"] is True


def test_opening_the_app_again_within_4_hours_adds_no_second_visit() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym)
    assert open_app(gym, user_id)["result"] == "checked_in"
    at(WEDNESDAY, 13, 59)
    assert open_app(gym, user_id)["result"] == "already_checked_in"
    assert len(counted(gym, member_id)) == 1
    at(WEDNESDAY, 14, 1)
    assert open_app(gym, user_id)["result"] == "checked_in"
    assert len(counted(gym, member_id)) == 2


def test_the_same_member_opens_the_app_500_metres_away_and_no_visit_is_recorded() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym)
    assert open_app(gym, user_id, FAR)["result"] == "too_far"
    assert visits_of(gym, member_id)["visits"] == []


def test_readings_less_accurate_than_100_metres_are_ignored() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    assert open_app(gym, user_id, {**NEAR, "accuracy_m": 150})["result"] == "not_accurate"
    assert open_app(gym, user_id, {**NEAR, "accuracy_m": 100})["result"] == "checked_in"


def test_opening_the_app_on_a_sunday_records_no_visit() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym)
    at(date(2026, 12, 27), 10)  # Sunday
    assert open_app(gym, user_id)["result"] == "closed"
    at(date(2026, 12, 28), 5, 30)  # Monday, before the 6 am opening.
    assert open_app(gym, user_id)["result"] == "closed"
    assert visits_of(gym, member_id)["visits"] == []


def test_location_check_in_is_off_without_consent_for_under_18s_and_when_the_owner_switches_it_off() -> None:
    gym = located_gym()
    _, no_consent = member_account(gym, consent=False)
    assert open_app(gym, no_consent)["result"] == "off"
    _, minor = member_account(gym, birth=date(2010, 1, 1))
    assert open_app(gym, minor)["result"] == "off"
    _, adult = member_account(gym)
    body = {"latitude": GYM_LAT, "longitude": GYM_LON, "checkin_radius_m": 100, "is_location_checkin_on": False}
    assert client(gym.owner_id).put("/api/v1/gym/location", json=body).status_code == 200
    assert open_app(gym, adult)["result"] == "off"


def test_an_account_under_18_cannot_turn_location_on() -> None:
    at(WEDNESDAY, 10)
    user_id = make_user("Young Person")
    with scoped_session() as session, acting_as_user(session, user_id):
        session.execute(update(User).where(User.id == user_id).values(date_of_birth=date(2012, 5, 5)))
    response = client(user_id).put("/api/v1/me/consents/location", json={"is_given": True})
    assert response.status_code == 422 and response.json()["code"] == "location_needs_adult"


def test_a_member_who_refuses_location_can_still_use_the_app_and_be_checked_in_by_the_desk() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym, consent=False)
    assert as_member(gym, user_id).get("/api/v1/me/visits").status_code == 200
    assert open_app(gym, user_id)["result"] == "off"
    assert check_in_by_desk(gym, member_id).status_code == 200
    assert len(counted(gym, member_id)) == 1


def test_a_member_can_withdraw_location_consent() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    assert as_member(gym, user_id).put("/api/v1/me/consents/location", json={"is_given": False}).status_code == 204
    assert open_app(gym, user_id)["result"] == "off"


def every_row_as_text() -> str:
    engine = create_engine(OWNER_URL)
    with engine.connect() as conn:
        tables = (
            conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'alembic_version'")
            )
            .scalars()
            .all()
        )
        dump = "\n".join(
            # The values themselves: printing a row shortens long values.
            value
            for table in tables
            for value in conn.execute(text(f"SELECT row_to_json(t)::text FROM {table} t")).scalars()
        )
    engine.dispose()
    return dump


def test_after_a_location_check_in_no_coordinates_are_found_in_the_database_or_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG")
    gym = located_gym()
    _, user_id = member_account(gym)
    assert open_app(gym, user_id)["result"] == "checked_in"
    open_app(gym, user_id, {**NEAR, "accuracy_m": 999})
    as_member(gym, user_id).post(
        "/api/v1/visits/location", json={**NEAR, "latitude": 123.4567891}, headers={"Idempotency-Key": "bad-reading-1"}
    )
    # Every app logger reaches the root logger, which caplog watches; search each
    # record's fields too, since the JSON log line includes extras.
    logs = caplog.text + "".join(str(record.__dict__) for record in caplog.records)
    dump = every_row_as_text()
    assert str(GYM_LAT) in dump, "the search can find coordinates: the gym's own are stored"
    for digits in ("18.5205123", "73.8568456", "123.4567891", "5205123", "8568456"):
        assert digits not in dump, f"{digits} found in the database"
        assert digits not in logs, f"{digits} found in the logs"


def test_the_member_can_undo_a_location_check_in_on_the_same_day() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym)
    visit_id = open_app(gym, user_id)["visit"]["id"]
    other = member_account(gym)[1]
    assert as_member(gym, other).post(f"/api/v1/visits/{visit_id}/undo").status_code == 404
    for _ in range(2):
        response = as_member(gym, user_id).post(f"/api/v1/visits/{visit_id}/undo")
        assert response.status_code == 200 and response.json()["cancel_kind"] == "undone"
    assert counted(gym, member_id) == []
    assert open_app(gym, user_id)["result"] == "undone", "opening the app again does not check them back in"
    assert check_in_by_desk(gym, member_id).json()["is_new_visit"] is True, "the desk still can"
    assert len(counted(gym, member_id)) == 1


def test_a_location_check_in_cannot_be_undone_the_next_day() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    visit_id = open_app(gym, user_id)["visit"]["id"]
    at(WEDNESDAY + timedelta(days=1), 9)
    response = as_member(gym, user_id).post(f"/api/v1/visits/{visit_id}/undo")
    assert response.status_code == 409 and response.json()["code"] == "cannot_undo"


def test_staff_check_a_member_in_by_name_and_the_record_shows_who_did_it() -> None:
    gym = located_gym()
    member_id, _ = member_account(gym, consent=False)
    first = check_in_by_desk(gym, member_id, key="desk-key-0001").json()
    again = check_in_by_desk(gym, member_id, key="desk-key-0001").json()
    assert first["is_new_visit"] is True and again["is_new_visit"] is False
    assert first["visit"]["method"] == "manual" and first["visit"]["recorded_by_name"] == "Iron House Gym Desk"
    with scoped_session(gym_id=gym.gym_id) as session:
        assert session.execute(text("SELECT count(*) FROM scans")).scalar() == 1


def test_a_member_who_opens_the_app_and_is_also_checked_in_by_the_desk_has_one_visit() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym)
    open_app(gym, user_id)
    at(WEDNESDAY, 11)
    assert check_in_by_desk(gym, member_id).json()["is_new_visit"] is False
    assert len(counted(gym, member_id)) == 1


def import_ended(gym: GymWorld, days_ago: int) -> UUID:
    today = WEDNESDAY
    start = (today - timedelta(days=days_ago + 90)).strftime("%d/%m/%Y")
    end = (today - timedelta(days=days_ago)).strftime("%d/%m/%Y")
    csv = f"name,mobile,plan_months,starts_on,ends_on\nOld Member,9811100000,3,{start},{end}\n"
    client(gym.owner_id).post("/api/v1/members/import", files={"file": ("l.csv", csv.encode())})
    return UUID(client(gym.front_desk_id).get("/api/v1/members").json()["items"][0]["id"])


def test_the_day_after_an_unpaid_end_date_the_member_is_expired_and_can_still_check_in() -> None:
    gym = located_gym()
    member_id = import_ended(gym, 1)
    response = check_in_by_desk(gym, member_id)
    assert response.status_code == 200 and response.json()["visit"]["member_status"] == "expired"


def test_a_member_marked_as_left_who_returns_is_checked_in_by_name_and_becomes_expired() -> None:
    gym = located_gym()
    member_id = import_ended(gym, 10)
    desk = client(gym.front_desk_id)
    assert desk.post(f"/api/v1/members/{member_id}/mark-left").json()["status"] == "inactive"
    assert check_in_by_desk(gym, member_id).json()["visit"]["member_status"] == "inactive"
    assert desk.get(f"/api/v1/members/{member_id}").json()["status"] == "expired"


def test_a_removed_member_cannot_be_checked_in() -> None:
    gym = located_gym()
    member_id, _ = member_account(gym)
    assert client(gym.owner_id).post(f"/api/v1/members/{member_id}/remove", json={}).status_code == 200
    response = check_in_by_desk(gym, member_id)
    assert response.status_code == 409 and response.json()["code"] == "member_removed"


def test_the_owner_corrects_a_visit_with_a_reason_and_the_original_is_kept() -> None:
    gym = located_gym()
    member_id, _ = member_account(gym)
    visit = check_in_by_desk(gym, member_id).json()["visit"]
    owner = client(gym.owner_id)
    earlier = datetime(2026, 12, 23, 7, 30, tzinfo=IST).isoformat()
    moved = owner.post(
        f"/api/v1/visits/{visit['id']}/correct",
        json={"action": "move", "started_at": earlier, "reason": "Came at 7:30"},
    ).json()
    assert moved["original_started_at"] == visit["started_at"] and moved["correction_reason"] == "Came at 7:30"
    assert datetime.fromisoformat(moved["started_at"]) == datetime.fromisoformat(earlier)
    removed = owner.post(
        f"/api/v1/visits/{visit['id']}/correct", json={"action": "remove", "reason": "Checked in the wrong person"}
    ).json()
    assert removed["is_counted"] is False and removed["cancel_kind"] == "removed"
    assert len(visits_of(gym, member_id)["visits"]) == 1, "the record is kept, marked as removed"
    with scoped_session(gym_id=gym.gym_id) as session:
        actions = session.execute(text("SELECT action FROM audit_entries WHERE entity = 'visit'")).scalars().all()
    assert sorted(actions) == ["visit.moved", "visit.removed"]
    future = (clock.now() + timedelta(hours=1)).isoformat()
    response = owner.post(
        f"/api/v1/visits/{visit['id']}/correct", json={"action": "move", "started_at": future, "reason": "x"}
    )
    assert response.status_code == 422


def test_scans_can_never_be_edited_or_deleted_in_the_database() -> None:
    gym = located_gym()
    member_id, _ = member_account(gym)
    check_in_by_desk(gym, member_id)
    for statement in ("UPDATE scans SET method = 'qr'", "DELETE FROM scans"):
        with pytest.raises(DBAPIError), scoped_session(gym_id=gym.gym_id) as session:
            session.execute(text(statement))


def test_a_member_who_comes_every_day_from_monday_to_saturday_shows_a_productivity_rate_of_100_percent() -> None:
    at(date(2026, 11, 30), 9)  # A Monday.
    gym = make_gym()
    finish_setup(gym)
    member = add_member(gym, starts_on="2026-11-30")
    pay(gym, member["id"])
    member_id = UUID(str(member["id"]))
    day = date(2026, 11, 30)
    while day <= date(2026, 12, 12):
        if day.weekday() != 6:
            at(day, 18)
            assert check_in_by_desk(gym, member_id).status_code == 200
        day += timedelta(days=1)
    at(date(2026, 12, 14), 8)  # The next Monday morning, before any visit.
    rate = visits_of(gym, member_id)["productivity"]
    assert rate == {"percent": 100, "visited_days": 12, "open_days": 12, "group": "regular"}


def test_before_any_open_day_has_passed_the_rate_is_too_early_to_say() -> None:
    gym = located_gym()
    member_id, _ = member_account(gym)
    assert visits_of(gym, member_id)["productivity"]["percent"] is None


def test_a_gym_with_no_opening_history_uses_its_current_opening_days() -> None:
    gym = located_gym()
    member_id, user_id = member_account(gym)
    with scoped_session(gym_id=gym.gym_id) as session:
        session.execute(text("DELETE FROM gym_opening_rules"))
    assert open_app(gym, user_id)["result"] == "checked_in"
    assert visits_of(gym, member_id)["productivity"]["percent"] == 100
