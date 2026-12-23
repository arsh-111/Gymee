"""Phase 8: joining a gym with its code, the owner's decision, and leaving (USR-1 to USR-8).

Tests named after Part A's acceptance tests keep those names.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.core.clock import clock
from app.main import app
from tests.factories import (
    GymWorld,
    add_member,
    client,
    deliver_messages,
    finish_setup,
    latest_code,
    make_gym,
    make_user,
    next_mobile,
    pay,
    plan_id_for,
    today_iso,
    user_mobile,
)

IST = ZoneInfo("Asia/Kolkata")


def at(day: int, hour: int = 10, minute: int = 0) -> datetime:
    """A moment in December 2026, India time. 23 December is a Wednesday."""
    moment = datetime(2026, 12, day, hour, minute, tzinfo=IST).astimezone(UTC)
    clock.freeze(moment)
    return moment


def ready_gym(code: str = "ironhouse-pune", name: str = "Iron House Gym") -> GymWorld:
    gym = make_gym(code, name)
    finish_setup(gym)
    return gym


def gym_code(gym: GymWorld) -> str:
    code: str = client(gym.owner_id).get("/api/v1/gym/code").json()["code"]
    return code


def lookup(person: UUID, code: str) -> Any:
    return client(person).post("/api/v1/gyms/lookup-code", json={"code": code})


def send_request(person: UUID, code: str, **extra: object) -> Any:
    return client(person).post("/api/v1/join-requests", json={"code": code, **extra})


def approve(gym: GymWorld, request_id: object, months: int = 3) -> Any:
    body = {"plan_id": plan_id_for(gym, months), "starts_on": today_iso()}
    return client(gym.owner_id).post(f"/api/v1/join-requests/{request_id}/approve", json=body)


def gyms_of(person: UUID) -> list[dict[str, Any]]:
    gyms: list[dict[str, Any]] = client(person).get("/api/v1/me").json()["gyms"]
    return gyms


def joined_member(gym: GymWorld, person: UUID) -> str:
    """The person asks with the code and the owner approves. Returns the member id."""
    sent = send_request(person, gym_code(gym))
    assert sent.status_code == 200, sent.text
    approved = approve(gym, sent.json()["request_id"])
    assert approved.status_code == 200, approved.text
    member_id: str = approved.json()["member_id"]
    return member_id


def test_a_person_enters_a_valid_gym_code_the_owner_approves_with_a_plan_and_gym_features_appear() -> None:
    gym = ready_gym()
    neha = make_user("Neha Kulkarni")
    code = gym_code(gym)

    # USR-3: the code finds the gym, and the person sees only its name and city.
    found = lookup(neha, f" {code[:3].lower()}-{code[3:]} ")
    assert found.status_code == 200, found.text
    assert found.json() == {"name": "Iron House Gym", "city": "Pune", "state": "Maharashtra"}

    sent = send_request(neha, code)
    assert sent.status_code == 200, sent.text
    assert sent.json()["status"] == "open" and sent.json()["gym_name"] == "Iron House Gym"
    assert gyms_of(neha) == []
    own = client(neha).get("/api/v1/me/join-requests").json()
    assert [(r["gym_name"], r["status"]) for r in own] == [("Iron House Gym", "open")]

    # USR-4: the owner sees the request with the name and mobile number.
    requests = client(gym.owner_id).get("/api/v1/join-requests").json()
    assert [(r["name"], r["mobile"], r["route"]) for r in requests] == [("Neha Kulkarni", user_mobile(neha), "code")]

    approved = approve(gym, sent.json()["request_id"])
    assert approved.status_code == 200, approved.text
    member_id = approved.json()["member_id"]

    # Gym features appear: the member role, the gym's record of them, Pending payment.
    assert [(g["name"], g["roles"]) for g in gyms_of(neha)] == [("Iron House Gym", ["member"])]
    neha_in_gym = client(neha, gym.gym_id)
    assert neha_in_gym.get("/api/v1/me/member-profile").status_code == 200
    assert neha_in_gym.get("/api/v1/me/fees").json()["status"] == "pending_payment"
    member = client(gym.front_desk_id).get(f"/api/v1/members/{member_id}").json()
    assert member["status"] == "pending_payment" and member["has_account"] is True
    pay(gym, member_id)
    assert client(gym.front_desk_id).get(f"/api/v1/members/{member_id}").json()["status"] == "active"
    assert client(neha).get("/api/v1/me/join-requests").json()[0]["status"] == "approved"
    assert client(gym.owner_id).get("/api/v1/join-requests").json() == []


def test_before_approval_that_person_cannot_check_in_or_see_any_gym_data() -> None:
    gym = ready_gym()
    person = make_user("Waiting Person")
    assert send_request(person, gym_code(gym)).json()["status"] == "open"
    member_id = add_member(gym, mobile=next_mobile())["id"]

    acting_in_gym = client(person, gym.gym_id)
    for path in (
        "/api/v1/me/member-profile",
        "/api/v1/me/visits",
        "/api/v1/me/fees",
        "/api/v1/me/qr-key",
        "/api/v1/plans",
        "/api/v1/members",
        f"/api/v1/members/{member_id}",
        "/api/v1/dashboard",
    ):
        assert acting_in_gym.get(path).status_code == 404, path
    checked_in = acting_in_gym.post("/api/v1/visits/location", json={"latitude": 18.52, "longitude": 73.85})
    assert checked_in.status_code == 404
    # Without naming the gym the answer is "join a gym first" (USR-7).
    refused = client(person).get("/api/v1/me/visits")
    assert refused.status_code == 403 and refused.json()["code"] == "no_gym"


def test_the_owner_replaces_the_code_and_the_old_one_is_refused() -> None:
    gym = ready_gym()
    person = make_user()
    old = gym_code(gym)
    replaced = client(gym.owner_id).post("/api/v1/gym/code/replace")
    assert replaced.status_code == 200, replaced.text
    new = replaced.json()["code"]
    assert new != old and replaced.json()["link"].endswith(f"/join?code={new}")
    refused = lookup(person, old)
    assert refused.status_code == 404 and refused.json()["code"] == "join_code_unknown"
    assert send_request(person, old).status_code == 404
    assert lookup(person, new).status_code == 200


def test_a_switched_off_code_is_refused_until_it_is_switched_on_again() -> None:
    gym = ready_gym()
    person = make_user()
    code = gym_code(gym)
    owner = client(gym.owner_id)
    assert owner.put("/api/v1/gym/code", json={"is_on": False}).json()["is_on"] is False
    assert lookup(person, code).status_code == 404
    assert owner.put("/api/v1/gym/code", json={"is_on": True}).json()["is_on"] is True
    assert lookup(person, code).status_code == 200


def test_a_gym_still_in_setup_cannot_be_joined_with_its_code() -> None:
    gym = make_gym()
    assert lookup(make_user(), gym_code(gym)).status_code == 404


def test_after_5_wrong_codes_a_person_must_wait_15_minutes() -> None:
    gym = ready_gym()
    person, other = make_user("Guesser"), make_user("Someone Else")
    code = gym_code(gym)
    start = at(23)
    for wrong in ("AAAAAA", "BBBBBB", "CCCCCC", "DDDDDD", "zz"):
        assert lookup(person, wrong).status_code == 404
    # USR-6: even the right code waits now, and sending a request is refused too.
    blocked = lookup(person, code)
    assert blocked.status_code == 429 and blocked.json()["code"] == "too_many_attempts"
    assert send_request(person, code).status_code == 429
    assert lookup(other, code).status_code == 200  # Someone else is not held up.
    clock.freeze(start + timedelta(minutes=14, seconds=59))
    assert lookup(person, code).status_code == 429
    clock.freeze(start + timedelta(minutes=15, seconds=1))
    assert lookup(person, code).status_code == 200


def test_the_code_joins_at_once_when_staff_already_added_that_number() -> None:
    gym = ready_gym()
    person = make_user("Added By Desk")
    member = add_member(gym, name="Added By Desk", mobile=user_mobile(person))
    joined = send_request(person, gym_code(gym))
    assert joined.status_code == 200, joined.text
    assert joined.json()["status"] == "joined" and joined.json()["request_id"] is None
    assert [g["roles"] for g in gyms_of(person)] == [["member"]]
    assert client(gym.owner_id).get("/api/v1/join-requests").json() == []
    detail = client(gym.front_desk_id).get(f"/api/v1/members/{member['id']}").json()
    assert detail["has_account"] is True
    again = send_request(person, gym_code(gym))
    assert again.status_code == 409 and again.json()["code"] == "already_member"


def test_requests_expire_after_7_days_and_the_person_can_ask_again() -> None:
    gym = ready_gym()
    person = make_user()
    start = at(23)
    first = send_request(person, gym_code(gym)).json()["request_id"]
    clock.freeze(start + timedelta(days=7))
    assert client(gym.owner_id).get("/api/v1/join-requests").json() == []
    late = approve(gym, first)
    assert late.status_code == 410 and late.json()["code"] == "request_expired"
    assert client(person).get("/api/v1/me/join-requests").json()[0]["status"] == "expired"
    second = send_request(person, gym_code(gym)).json()["request_id"]
    assert second != first
    assert [r["id"] for r in client(gym.owner_id).get("/api/v1/join-requests").json()] == [second]


def test_sending_the_same_request_twice_keeps_one_open_request() -> None:
    gym = ready_gym()
    person = make_user()
    first = send_request(person, gym_code(gym)).json()
    second = send_request(person, gym_code(gym)).json()
    assert first == second
    assert len(client(gym.owner_id).get("/api/v1/join-requests").json()) == 1


def test_the_owner_declines_a_request_and_the_person_sees_it_declined() -> None:
    gym = ready_gym()
    person = make_user()
    request_id = send_request(person, gym_code(gym)).json()["request_id"]
    declined = client(gym.owner_id).post(f"/api/v1/join-requests/{request_id}/decline")
    assert declined.status_code == 200, declined.text
    assert client(person).get("/api/v1/me/join-requests").json()[0]["status"] == "declined"
    assert gyms_of(person) == []
    late = approve(gym, request_id)
    assert late.status_code == 409 and late.json()["code"] == "request_decided"


def test_only_what_the_person_chose_to_share_reaches_the_owner() -> None:
    gym = ready_gym()
    private, sharing = signed_up("Private Person", "1994-05-06"), signed_up("Sharing Person", "1990-01-02")
    send_request(private, gym_code(gym))
    request_id = send_request(sharing, gym_code(gym), share_date_of_birth=True).json()["request_id"]
    seen = {r["name"]: r for r in client(gym.owner_id).get("/api/v1/join-requests").json()}
    assert seen["Private Person"]["date_of_birth"] is None
    assert seen["Sharing Person"]["date_of_birth"] == "1990-01-02"
    member_id = approve(gym, request_id).json()["member_id"]
    detail = client(gym.owner_id).get(f"/api/v1/members/{member_id}").json()
    assert detail["date_of_birth"] == "1990-01-02"


def signed_up(name: str, birth: str) -> UUID:
    """A free account made through sign-up (USR-9), with a birth date."""
    mobile = next_mobile()
    anyone = client()
    assert anyone.post("/api/v1/auth/otp/request", json={"mobile": mobile, "purpose": "signup"}).status_code == 202
    body = {
        "mobile": mobile,
        "code": latest_code(mobile),
        "name": name,
        "date_of_birth": birth,
        "accepted_notice": True,
    }
    assert anyone.post("/api/v1/auth/signup", json=body).status_code == 200
    return UUID(anyone.get("/api/v1/me").json()["user_id"])


def test_staff_add_a_number_that_has_an_account_and_after_accepting_the_person_still_has_one_account() -> None:
    gym = ready_gym()
    person = make_user("Has Account")
    mobile = user_mobile(person)
    member = add_member(gym, name="Has Account", mobile=mobile)
    link = next(m for m in deliver_messages() if m["to"] == mobile)["params"]["link"]  # type: ignore[index]
    token = str(link).rsplit("/", 1)[-1]
    anyone = client()
    assert anyone.post(f"/api/v1/invitations/{token}/send-code").status_code == 202
    assert anyone.post(f"/api/v1/invitations/{token}/accept", json={"code": latest_code(mobile)}).status_code == 200
    me = anyone.get("/api/v1/me").json()
    assert me["user_id"] == str(person)
    assert [g["roles"] for g in me["gyms"]] == [["member"]]
    detail = client(gym.front_desk_id).get(f"/api/v1/members/{member['id']}").json()
    assert detail["has_account"] is True


def test_a_member_leaves_the_gym_and_loses_gym_features_and_the_gym_still_has_their_past_visits_and_payments() -> None:
    at(23)
    gym = ready_gym()
    person = make_user("Leaving Member")
    member_id = joined_member(gym, person)
    pay(gym, member_id)
    desk = client(gym.front_desk_id)
    visit = desk.post(
        "/api/v1/visits/manual", json={"member_id": member_id}, headers={"Idempotency-Key": str(uuid.uuid4())}
    )
    assert visit.status_code == 200, visit.text

    left = client(person).post(f"/api/v1/me/gyms/{gym.gym_id}/leave")
    assert left.status_code == 204, left.text

    # USR-7, USR-8: gym features are gone at once.
    assert gyms_of(person) == []
    assert client(person, gym.gym_id).get("/api/v1/me/visits").status_code == 404
    assert client(person, gym.gym_id).get("/api/v1/me/fees").status_code == 404
    # The gym keeps its records; the person shows as Inactive, so reminders stop.
    detail = desk.get(f"/api/v1/members/{member_id}").json()
    assert detail["status"] == "inactive" and detail["left_at"] is not None
    assert len(desk.get(f"/api/v1/members/{member_id}/visits").json()["visits"]) == 1
    assert len(desk.get(f"/api/v1/members/{member_id}/payments").json()) == 1
    # Leaving twice is refused: they are no longer a member there.
    assert client(person).post(f"/api/v1/me/gyms/{gym.gym_id}/leave").status_code == 404


def test_leaving_stops_the_members_card_at_the_entrance() -> None:
    gym = ready_gym()
    person = make_user("Card Holder")
    member_id = joined_member(gym, person)
    pay(gym, member_id)
    assert client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/card").status_code == 200
    device = paired_device(gym)
    before = device.get("/api/v1/sync/members").json()
    assert next(m for m in before["members"] if m["id"] == member_id)["card_hashes"] != []
    client(person).post(f"/api/v1/me/gyms/{gym.gym_id}/leave")
    after = device.get("/api/v1/sync/members", params={"cursor": before["cursor"]}).json()
    entry = next(m for m in after["members"] if m["id"] == member_id)
    assert entry["card_hashes"] == [] and entry["status"] == "inactive"


def paired_device(gym: GymWorld) -> TestClient:
    response = client(gym.owner_id).post("/api/v1/gym/devices", json={"name": "Entrance phone"})
    assert response.status_code == 201, response.text
    return TestClient(app, headers={"Authorization": f"Device {response.json()['token']}"})


def test_a_member_marked_as_left_who_pays_again_is_active_and_gets_reminders_again() -> None:
    at(23)
    gym = ready_gym()
    # Three months from 10 September ended on 9 December: Expired, not yet Inactive.
    member_id = add_member(gym, starts_on="2026-09-10")["id"]
    pay(gym, member_id, as_owner=True, paid_on="2026-09-10")
    desk, owner = client(gym.front_desk_id), client(gym.owner_id)
    assert desk.get(f"/api/v1/members/{member_id}").json()["status"] == "expired"
    assert owner.post(f"/api/v1/members/{member_id}/mark-left").status_code == 200
    assert desk.get(f"/api/v1/members/{member_id}").json()["status"] == "inactive"
    pay(gym, member_id)
    detail = desk.get(f"/api/v1/members/{member_id}").json()
    assert detail["status"] == "active" and detail["left_at"] is None


def test_a_returning_person_keeps_one_record_with_a_new_period() -> None:
    gym = ready_gym()
    person = make_user("Comes Back")
    member_id = joined_member(gym, person)
    client(person).post(f"/api/v1/me/gyms/{gym.gym_id}/leave")
    # Having left, they ask again: the owner decides, the code does not let them straight in.
    sent = send_request(person, gym_code(gym))
    assert sent.json()["status"] == "open"
    assert approve(gym, sent.json()["request_id"]).json()["member_id"] == member_id
    detail = client(gym.front_desk_id).get(f"/api/v1/members/{member_id}").json()
    assert detail["status"] == "pending_payment" and detail["left_at"] is None
    assert [g["roles"] for g in gyms_of(person)] == [["member"]]


def test_nobody_can_cancel_someone_elses_request_or_leave_a_gym_they_are_not_in() -> None:
    gym = ready_gym()
    person, stranger = make_user("Asker"), make_user("Stranger")
    request_id = send_request(person, gym_code(gym)).json()["request_id"]
    assert client(stranger).post(f"/api/v1/me/join-requests/{request_id}/cancel").status_code == 404
    assert client(stranger).get("/api/v1/me/join-requests").json() == []
    assert client(stranger).post(f"/api/v1/me/gyms/{gym.gym_id}/leave").status_code == 404
    # The owner holds a role there, but not the member role, so there is nothing to leave.
    assert client(gym.owner_id).post(f"/api/v1/me/gyms/{gym.gym_id}/leave").status_code == 404
    assert client(person).post(f"/api/v1/me/join-requests/{request_id}/cancel").status_code == 200
    assert client(person).get("/api/v1/me/join-requests").json()[0]["status"] == "cancelled"


def test_a_stranger_declines_an_invitation_sent_to_the_wrong_number() -> None:
    gym = ready_gym()
    wrong_number = next_mobile()
    add_member(gym, name="Typed Wrong", mobile=wrong_number)
    link = next(m for m in deliver_messages() if m["to"] == wrong_number)["params"]["link"]  # type: ignore[index]
    token = str(link).rsplit("/", 1)[-1]
    anyone = client()
    view = anyone.get(f"/api/v1/invitations/{token}").json()
    assert view["gym_name"] == "Iron House Gym"
    assert anyone.post(f"/api/v1/invitations/{token}/decline").status_code == 200
    assert anyone.get(f"/api/v1/invitations/{token}").json()["state"] == "declined"
    assert anyone.post(f"/api/v1/invitations/{token}/send-code").status_code == 410
    assert anyone.post(f"/api/v1/invitations/{token}/decline").status_code == 200  # Repeating changes nothing.
