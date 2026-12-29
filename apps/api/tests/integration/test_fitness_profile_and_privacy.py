"""Phase 8: the five questions (USR-10, B11 health consent) and the person's data download
and deletion (USR-15, Part A "Privacy")."""

import json
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text

from app import admin
from app.core.db import scoped_session
from tests.factories import (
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
)

ANSWERS: dict[str, Any] = {
    "goal": "build_muscle",
    "experience": "new",
    "days_per_week": 3,
    "equipment": "full_gym",
    "conditions": ["knee"],
    "health_consent": True,
}


def answer(person: UUID, **changes: object) -> Any:
    return client(person).put("/api/v1/training/profile", json={**ANSWERS, **changes})


def member_of_gym(name: str = "Asha Kale") -> tuple[Any, UUID, str]:
    """A gym, and a person who joined it with the code and paid."""
    gym = make_gym()
    finish_setup(gym)
    person = make_user(name)
    code = client(gym.owner_id).get("/api/v1/gym/code").json()["code"]
    request_id = client(person).post("/api/v1/join-requests", json={"code": code}).json()["request_id"]
    body = {"plan_id": plan_id_for(gym, 3), "starts_on": today_iso()}
    member_id: str = (
        client(gym.owner_id).post(f"/api/v1/join-requests/{request_id}/approve", json=body).json()["member_id"]
    )
    pay(gym, member_id)
    return gym, person, member_id


def test_a_person_answers_five_questions_and_gets_them_back() -> None:
    person = make_user()
    assert client(person).get("/api/v1/training/profile").json() is None
    saved = answer(person)
    assert saved.status_code == 200, saved.text
    assert saved.json() == {
        "goal": "build_muscle",
        "experience": "new",
        "days_per_week": 3,
        "equipment": "full_gym",
        "conditions": ["knee"],
        "has_health_consent": True,
        "needs_doctor": False,
    }
    assert answer(person, days_per_week=4).json()["days_per_week"] == 4
    assert client(person).get("/api/v1/training/profile").json()["days_per_week"] == 4


def test_health_answers_need_their_own_consent() -> None:
    person = make_user()
    refused = answer(person, health_consent=False)
    assert refused.status_code == 422 and refused.json()["code"] == "health_consent_required"
    quiet = answer(person, health_consent=False, conditions=["prefer_not_to_say"])
    assert quiet.status_code == 200 and quiet.json()["has_health_consent"] is False
    assert "health_data" not in client(person).get("/api/v1/me").json()["consents"]
    assert answer(person).json()["has_health_consent"] is True
    assert "health_data" in client(person).get("/api/v1/me").json()["consents"]
    mixed = answer(person, conditions=["none", "knee"])
    assert mixed.status_code == 422 and mixed.json()["field"] == "conditions"


def test_a_heart_condition_means_see_a_doctor_first() -> None:
    person = make_user()
    assert answer(person, conditions=["heart_condition"]).json()["needs_doctor"] is True


def test_withdrawing_health_consent_erases_the_health_answers() -> None:
    person = make_user()
    answer(person, conditions=["lower_back", "shoulder"])
    assert client(person).put("/api/v1/training/health-consent", json={"is_given": False}).status_code == 204
    profile = client(person).get("/api/v1/training/profile").json()
    assert profile["conditions"] == ["prefer_not_to_say"] and profile["has_health_consent"] is False
    assert profile["goal"] == "build_muscle"  # The other answers stay.


def test_the_owner_and_front_desk_never_see_a_members_health_answers() -> None:
    gym, person, member_id = member_of_gym()
    answer(person, conditions=["pregnancy"])
    for staff in (gym.owner_id, gym.front_desk_id):
        c = client(staff)
        for path in (f"/api/v1/members/{member_id}", "/api/v1/members", "/api/v1/dashboard"):
            assert "pregnancy" not in c.get(path).text, path
        assert c.get("/api/v1/training/profile").json() is None  # Only their own, and they have none.
    # B11 in the database: acting for the gym, the profile table shows nothing.
    with scoped_session(gym_id=gym.gym_id, user_id=gym.owner_id) as session:
        assert session.execute(text("SELECT count(*) FROM fitness_profiles")).scalar_one() == 0


def test_a_person_downloads_their_data() -> None:
    gym, person, member_id = member_of_gym("Download Person")
    answer(person)
    came = client(gym.front_desk_id).post(
        "/api/v1/visits/manual", json={"member_id": member_id}, headers={"Idempotency-Key": "their-one-visit"}
    )
    assert came.status_code == 200, came.text
    deliver_messages()
    response = client(person).get("/api/v1/me/data")
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    data = response.json()
    assert data["account"]["name"] == "Download Person"
    assert {c["purpose"] for c in data["consents"]} == {"health_data"}
    assert data["fitness_profile"]["goal"] == "build_muscle"
    assert data["gyms"] == [{"name": "Iron House Gym", "city": "Pune", "roles": ["member"]}]
    assert [r["status"] for r in data["join_requests"]] == ["approved"]
    record = data["gym_records"][0]
    assert record["gym"] == "Iron House Gym" and record["periods"][0]["is_paid"] is True
    # Part A "Privacy": everything the gym and the app keep, not only the profile.
    assert [m["about"] for m in record["messages"]][-1] == "receipt"
    paid = data["payments"][0]["fees"][0]
    assert paid["amount_paise"] == 250_000 and paid["receipt_number"]
    assert data["visits"][0]["gym"] == "Iron House Gym" and data["visits"][0]["is_counted"] is True
    assert data["sign_ins"][0]["ended_at"] is None
    # Someone else's download holds none of this.
    assert client(make_user("Other")).get("/api/v1/me/data").json()["gym_records"] == []


def test_deleting_training_data_keeps_the_account() -> None:
    person = make_user()
    answer(person)
    assert client(person).post("/api/v1/me/training-data/delete").status_code == 204
    assert client(person).get("/api/v1/training/profile").json() is None
    me = client(person).get("/api/v1/me").json()
    assert "health_data" not in me["consents"]


def test_deleting_the_account_needs_a_fresh_code_and_the_gym_keeps_its_payments() -> None:
    gym, person, member_id = member_of_gym("Deleting Person")
    answer(person)
    mine = client(person, gym.gym_id)
    profile = {
        "date_of_birth": "1995-04-02",
        "emergency_name": "Lata",
        "emergency_mobile": "9822222222",
        "accepted_notice": True,
    }
    assert mine.put("/api/v1/me/member-profile", json=profile).status_code == 200
    mobile = mine.get("/api/v1/me").json()["mobile"]

    signed_in = client(person)
    assert signed_in.post("/api/v1/me/delete/send-code").status_code == 202
    code = latest_code(mobile)
    wrong = signed_in.post("/api/v1/me/delete", json={"code": "000000" if code != "000000" else "111111"})
    assert wrong.status_code == 400 and wrong.json()["code"] == "wrong_code"
    assert signed_in.get("/api/v1/me").status_code == 200  # Nothing happened.
    deleted = signed_in.post("/api/v1/me/delete", json={"code": code})
    assert deleted.status_code == 200, deleted.text

    # Signed out everywhere: the session no longer works.
    assert client(person).get("/api/v1/me").status_code == 401
    # The gym keeps the name and number its receipts need, and the payment; the rest is erased.
    detail = client(gym.owner_id).get(f"/api/v1/members/{member_id}").json()
    assert detail["name"] == "Deleting Person" and detail["mobile"] == mobile
    assert detail["has_account"] is False and detail["status"] == "inactive"
    assert detail["date_of_birth"] is None and detail["emergency_name"] is None
    assert len(client(gym.owner_id).get(f"/api/v1/members/{member_id}/payments").json()) == 1
    # The number is free again: signing up makes a new, empty account.
    again = client()
    again.post("/api/v1/auth/otp/request", json={"mobile": mobile, "purpose": "signup"})
    body = {
        "mobile": mobile,
        "code": latest_code(mobile),
        "name": "New Start",
        "date_of_birth": "1995-04-02",
        "accepted_notice": True,
    }
    assert again.post("/api/v1/auth/signup", json=body).status_code == 200
    fresh = again.get("/api/v1/me").json()
    assert fresh["user_id"] != str(person) and fresh["gyms"] == []
    assert again.get("/api/v1/training/profile").json() is None


def test_an_owner_cannot_delete_their_account_while_running_a_gym() -> None:
    gym = make_gym()
    refused = client(gym.owner_id).post("/api/v1/me/delete", json={"code": "123456"})
    assert refused.status_code == 409 and refused.json()["code"] == "has_gym_roles"
    assert client(gym.owner_id).get("/api/v1/me").status_code == 200


def test_a_person_without_a_gym_can_delete_their_account() -> None:
    mobile = next_mobile()
    person = make_user("Solo", mobile=mobile)
    c = client(person)
    c.post("/api/v1/me/delete/send-code")
    assert c.post("/api/v1/me/delete", json={"code": latest_code(mobile)}).status_code == 200
    assert client(person).get("/api/v1/me").status_code == 401


def test_the_operator_helps_someone_who_wrote_to_us_and_cannot_sign_in(capsys: pytest.CaptureFixture[str]) -> None:
    gym, person, member_id = member_of_gym("Writing Person")
    mobile = client(person).get("/api/v1/me").json()["mobile"]
    signed_in = client(person)

    def run(command: str) -> tuple[int, str]:
        capsys.readouterr()
        return admin.main([command, "--mobile", mobile]), capsys.readouterr().out

    assert run("sign-out-person")[0] == 0
    assert signed_in.get("/api/v1/me").status_code == 401

    code, printed = run("export-person")
    copy = json.loads(printed)
    assert code == 0 and copy["account"]["name"] == "Writing Person"
    assert copy["gym_records"][0]["mobile"] == mobile and len(copy["payments"][0]["fees"]) == 1

    assert run("erase-person")[0] == 0
    detail = client(gym.owner_id).get(f"/api/v1/members/{member_id}").json()
    assert detail["has_account"] is False
    assert run("erase-person")[0] == 1  # No account uses this number any more.
