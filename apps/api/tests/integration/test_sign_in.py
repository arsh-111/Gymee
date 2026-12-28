"""AUTH-1 to AUTH-5, USR-1, USR-9."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core import security
from app.core.clock import clock
from app.core.settings import get_settings
from tests.factories import client, latest_code, make_gym, make_user, next_mobile, user_mobile


def _request_code(c, mobile: str, purpose: str = "login") -> None:
    assert c.post("/api/v1/auth/otp/request", json={"mobile": mobile, "purpose": purpose}).status_code == 202


def test_member_signs_in_with_a_one_time_code() -> None:
    user_id = make_user("Rahul")
    mobile = user_mobile(user_id)
    c = client()
    _request_code(c, mobile)
    response = c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": latest_code(mobile)})
    assert response.status_code == 200
    me = c.get("/api/v1/me").json()
    assert me["user_id"] == str(user_id) and me["gyms"] == []


def test_codes_expire_after_five_minutes() -> None:
    mobile = user_mobile(make_user())
    c = client()
    _request_code(c, mobile)
    code = latest_code(mobile)
    clock.freeze(clock.now() + timedelta(minutes=5, seconds=1))
    response = c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": code})
    assert response.status_code == 400 and response.json()["code"] == "code_expired"


def test_codes_lock_after_five_wrong_tries() -> None:
    mobile = user_mobile(make_user())
    c = client()
    _request_code(c, mobile)
    code = latest_code(mobile)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": wrong}).status_code == 400
    locked = c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": code})
    assert locked.status_code == 429


def test_code_requests_are_limited_per_number() -> None:
    mobile = next_mobile()
    c = client()
    for _ in range(5):
        _request_code(c, mobile)
    assert c.post("/api/v1/auth/otp/request", json={"mobile": mobile}).status_code == 429


def test_password_tries_are_limited_per_number_and_per_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "PASSWORD_TRIES_PER_NUMBER", 3)
    monkeypatch.setattr(get_settings(), "PASSWORD_TRIES_PER_ADDRESS", 5)
    c = client()
    first = next_mobile()
    for _ in range(3):
        assert c.post("/api/v1/auth/login", json={"mobile": first, "password": "wrong-pass-1"}).status_code != 429
    assert c.post("/api/v1/auth/login", json={"mobile": first, "password": "wrong-pass-1"}).status_code == 429
    second = next_mobile()
    for _ in range(2):
        assert c.post("/api/v1/auth/login", json={"mobile": second, "password": "wrong-pass-1"}).status_code != 429
    refused = c.post("/api/v1/auth/login", json={"mobile": second, "password": "wrong-pass-1"})
    assert refused.status_code == 429, "five tries from one address, whatever the numbers"


def test_an_unknown_number_costs_the_same_password_check_as_a_wrong_password(monkeypatch: pytest.MonkeyPatch) -> None:
    # A quicker answer for numbers without an account would let anyone list who has one.
    real = security._hasher
    calls: list[str] = []

    class CountingHasher:
        def hash(self, password: str) -> str:
            calls.append("hash")
            return real.hash(password)

        def verify(self, password_hash: str, password: str) -> bool:
            calls.append("verify")
            return real.verify(password_hash, password)

    monkeypatch.setattr(security, "_hasher", CountingHasher())
    unknown = client().post("/api/v1/auth/login", json={"mobile": next_mobile(), "password": "wrong-pass-1"})
    assert unknown.status_code == 401 and unknown.json()["code"] == "invalid_login"
    assert calls == ["hash"], "the unknown number went through a full password hash"


def test_owner_needs_password_and_a_code_on_a_new_device() -> None:
    world = make_gym()
    mobile = user_mobile(world.owner_id)
    c = client()
    # AUTH-2: a code alone is not enough for staff.
    _request_code(c, mobile)
    refused = c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": latest_code(mobile)})
    assert refused.json()["code"] == "password_required"

    first = c.post("/api/v1/auth/login", json={"mobile": mobile, "password": "owner-pass-1"}).json()
    assert first == {"signed_in": False, "second_factor_required": True}
    done = c.post("/api/v1/auth/login/second-factor", json={"mobile": mobile, "code": latest_code(mobile)})
    assert done.json()["signed_in"] is True

    # Same device next time: password only.
    again = c.post("/api/v1/auth/login", json={"mobile": mobile, "password": "owner-pass-1"}).json()
    assert again["signed_in"] is True
    # A different device: code again.
    other = client().post("/api/v1/auth/login", json={"mobile": mobile, "password": "owner-pass-1"}).json()
    assert other["second_factor_required"] is True


def test_wrong_password_is_refused_without_saying_why() -> None:
    world = make_gym()
    response = client().post(
        "/api/v1/auth/login", json={"mobile": user_mobile(world.owner_id), "password": "nope-nope"}
    )
    assert response.status_code == 401 and response.json()["code"] == "invalid_login"


def test_refresh_rotates_and_a_reused_token_ends_every_session() -> None:
    mobile = user_mobile(make_user())
    c = client()
    _request_code(c, mobile)
    c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": latest_code(mobile)})
    old_refresh = c.cookies.get("refresh_token")
    assert c.post("/api/v1/auth/refresh").status_code == 200
    assert c.cookies.get("refresh_token") != old_refresh

    thief = client()
    thief.cookies.set("refresh_token", old_refresh, path="/api/v1/auth")
    assert thief.post("/api/v1/auth/refresh").status_code == 401
    # The real owner of the session is now signed out too.
    assert c.get("/api/v1/me").status_code == 401


def _signed_in_with_code() -> TestClient:
    mobile = user_mobile(make_user())
    c = client()
    _request_code(c, mobile)
    c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": latest_code(mobile)})
    return c


def _holding(refresh_token: str) -> TestClient:
    c = client()
    c.cookies.set("refresh_token", refresh_token, path="/api/v1/auth")
    return c


def test_renewing_again_after_a_lost_answer_is_not_a_stolen_token() -> None:
    # A phone that lost signal still holds the old token and asks again with the same key.
    c = _signed_in_with_code()
    old_refresh = c.cookies["refresh_token"]
    attempt = {"Idempotency-Key": "attempt-0001"}
    assert c.post("/api/v1/auth/refresh", headers=attempt).status_code == 200

    phone = _holding(old_refresh)
    again = phone.post("/api/v1/auth/refresh", headers=attempt)
    assert again.status_code == 200 and again.cookies["refresh_token"] == c.cookies["refresh_token"]
    assert phone.get("/api/v1/me").status_code == 200


@pytest.mark.parametrize("key", ["attempt-0002", None])
def test_an_old_token_without_the_phones_own_key_ends_every_session(key: str | None) -> None:
    c = _signed_in_with_code()
    old_refresh = c.cookies["refresh_token"]
    assert c.post("/api/v1/auth/refresh", headers={"Idempotency-Key": "attempt-0001"}).status_code == 200

    thief = _holding(old_refresh)
    assert thief.post("/api/v1/auth/refresh", headers={"Idempotency-Key": key} if key else {}).status_code == 401
    assert c.get("/api/v1/me").status_code == 401


def test_logout_all_ends_every_device() -> None:
    user_id = make_user()
    phone, laptop = client(user_id), client(user_id)
    assert phone.post("/api/v1/auth/logout-all").status_code == 200
    assert laptop.get("/api/v1/me").status_code == 401


def test_sign_up_without_a_gym_and_one_account_per_number() -> None:
    mobile = next_mobile()
    c = client()
    _request_code(c, mobile, "signup")
    body = {
        "mobile": mobile,
        "code": latest_code(mobile),
        "name": "Neha",
        "date_of_birth": "1995-04-02",
        "accepted_notice": True,
    }
    assert c.post("/api/v1/auth/signup", json=body).status_code == 200
    me = c.get("/api/v1/me").json()
    assert me["name"] == "Neha" and me["consents"] == ["privacy_notice"]

    # USR-1: signing up again with the same number signs into the same account.
    c2 = client()
    _request_code(c2, mobile, "signup")
    body["code"] = latest_code(mobile)
    c2.post("/api/v1/auth/signup", json=body)
    assert c2.get("/api/v1/me").json()["user_id"] == me["user_id"]


def test_under_18s_need_a_parent_to_agree() -> None:
    mobile = next_mobile()
    c = client()
    _request_code(c, mobile, "signup")
    birth = date(clock.now().year - 15, 1, 1).isoformat()
    body = {
        "mobile": mobile,
        "code": latest_code(mobile),
        "name": "Kid",
        "date_of_birth": birth,
        "accepted_notice": True,
    }
    response = c.post("/api/v1/auth/signup", json=body)
    assert response.status_code == 422 and response.json()["code"] == "parent_consent_required"


def test_changes_without_the_same_site_header_are_refused() -> None:
    from app.main import app

    response = TestClient(app).post("/api/v1/auth/otp/request", json={"mobile": next_mobile()})
    assert response.status_code == 403
