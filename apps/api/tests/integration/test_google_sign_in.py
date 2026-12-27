"""AUTH-7: "Continue with Google", against the fake Google."""

from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.clock import clock
from app.core.settings import get_settings
from app.integrations.google import get_google_sign_in
from app.integrations.google.fake import fake_code
from tests.factories import add_role, client, latest_code, make_gym, make_user, next_mobile, user_mobile


def _go_to_google(c: TestClient, next_path: str | None = None) -> dict[str, str]:
    """Start a Google sign-in; returns the state and nonce Google was given."""
    params = {"next": next_path} if next_path else {}
    started = c.get("/api/v1/auth/google/start", params=params, follow_redirects=False)
    assert started.status_code == 302
    query = parse_qs(urlparse(started.headers["location"]).query)
    return {"state": query["state"][0], "nonce": query["nonce"][0]}


def _google_answers(c: TestClient, email: str, name: str = "Asha Rao", next_path: str | None = None) -> httpx.Response:
    sent = _go_to_google(c, next_path)
    code = fake_code(email, name, sent["nonce"])
    return c.get("/api/v1/auth/google/callback", params={"code": code, "state": sent["state"]}, follow_redirects=False)


def _confirm_number(c: TestClient, mobile: str) -> None:
    assert c.post("/api/v1/auth/otp/request", json={"mobile": mobile}).status_code == 202
    response = c.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": latest_code(mobile)})
    assert response.status_code == 200, response.text


def test_first_google_sign_in_confirms_the_number_once_then_google_alone_signs_in() -> None:
    user_id = make_user("Asha")
    mobile = user_mobile(user_id)
    first = client()
    answer = _google_answers(first, "asha@example.com")
    assert answer.headers["location"] == "/login?google=confirm"
    assert first.get("/api/v1/auth/google").json()["pending_email"] == "asha@example.com"
    _confirm_number(first, mobile)
    me = first.get("/api/v1/me").json()
    assert me["user_id"] == str(user_id) and me["has_google"] and me["email"] == "asha@example.com"
    assert first.get("/api/v1/auth/google").json()["pending_email"] is None, "the waiting account is used up"

    later = client()
    signed_in = _google_answers(later, "asha@example.com", next_path="/progress")
    assert signed_in.headers["location"] == "/login?google=signed_in&next=%2Fprogress"
    assert later.get("/api/v1/me").json()["user_id"] == str(user_id)


def test_a_new_person_signs_up_after_google_and_the_account_is_linked() -> None:
    c = client()
    _google_answers(c, "new.person@example.com", name="New Person")
    assert c.get("/api/v1/auth/google").json()["pending_name"] == "New Person"
    mobile = next_mobile()
    assert c.post("/api/v1/auth/otp/request", json={"mobile": mobile, "purpose": "signup"}).status_code == 202
    created = c.post(
        "/api/v1/auth/signup",
        json={
            "mobile": mobile,
            "code": latest_code(mobile),
            "name": "New Person",
            "date_of_birth": "1995-04-02",
            "accepted_notice": True,
        },
    )
    assert created.status_code == 200
    assert client().get("/api/v1/me").status_code == 401
    again = client()
    _google_answers(again, "new.person@example.com")
    assert again.get("/api/v1/me").json()["mobile"] == mobile


def test_google_never_signs_in_an_owner_or_front_desk() -> None:
    # AUTH-2: they keep their password, even when the Google account was linked as a member.
    member = make_user("Later Owner")
    c = client()
    _google_answers(c, "later.owner@example.com")
    _confirm_number(c, user_mobile(member))
    world = make_gym()
    add_role(world.gym_id, member, "owner")
    refused = _google_answers(client(), "later.owner@example.com")
    assert refused.headers["location"] == "/login?google=password_required"


def test_a_code_from_another_browser_or_a_forged_state_finishes_nothing() -> None:
    attacker = client()
    sent = _go_to_google(attacker)
    code = fake_code("victim@example.com", "Victim", sent["nonce"])
    victim = client()  # never started a sign-in, so has no flow cookie
    answer = victim.get(
        "/api/v1/auth/google/callback", params={"code": code, "state": sent["state"]}, follow_redirects=False
    )
    assert answer.headers["location"] == "/login?google=failed"
    forged = attacker.get(
        "/api/v1/auth/google/callback", params={"code": code, "state": "guess"}, follow_redirects=False
    )
    assert forged.headers["location"] == "/login?google=failed"


def test_a_code_made_for_another_sign_in_is_refused() -> None:
    c = client()
    sent = _go_to_google(c)
    stale = fake_code("someone@example.com", "Someone", "another-nonce")
    answer = c.get(
        "/api/v1/auth/google/callback", params={"code": stale, "state": sent["state"]}, follow_redirects=False
    )
    assert answer.headers["location"] == "/login?google=failed"


def test_cancelling_at_google_comes_back_to_the_sign_in_screen() -> None:
    c = client()
    _go_to_google(c)
    answer = c.get("/api/v1/auth/google/callback", params={"error": "access_denied"}, follow_redirects=False)
    assert answer.headers["location"] == "/login?google=cancelled"


def test_a_google_account_signs_in_to_one_person_only() -> None:
    first, second = make_user("First"), make_user("Second")
    one, two = client(), client()
    _google_answers(one, "shared@example.com")
    _google_answers(two, "shared@example.com")  # both browsers now wait with the same Google account
    _confirm_number(one, user_mobile(first))
    mobile = user_mobile(second)
    assert two.post("/api/v1/auth/otp/request", json={"mobile": mobile}).status_code == 202
    refused = two.post("/api/v1/auth/otp/verify", json={"mobile": mobile, "code": latest_code(mobile)})
    assert refused.status_code == 409 and refused.json()["code"] == "google_in_use"
    assert _google_answers(client(), "shared@example.com").status_code == 302
    assert client().get("/api/v1/me").status_code == 401


def test_waiting_to_confirm_the_number_ends_after_ten_minutes() -> None:
    user_id = make_user("Slow")
    c = client()
    _google_answers(c, "slow@example.com")
    clock.freeze(clock.now() + timedelta(minutes=10, seconds=1))
    assert c.get("/api/v1/auth/google").json()["is_waiting"] is False
    _confirm_number(c, user_mobile(user_id))
    assert c.get("/api/v1/me").json()["has_google"] is False


def test_stopping_google_sign_in_means_the_number_is_asked_again() -> None:
    user_id = make_user("Stopper")
    c = client()
    _google_answers(c, "stopper@example.com")
    _confirm_number(c, user_mobile(user_id))
    assert c.delete("/api/v1/me/google").status_code == 204
    assert c.get("/api/v1/me").json()["has_google"] is False
    assert _google_answers(client(), "stopper@example.com").headers["location"] == "/login?google=confirm"


def test_a_deleted_account_frees_its_google_account() -> None:
    user_id = make_user("Leaver")
    mobile = user_mobile(user_id)
    c = client()
    _google_answers(c, "leaver@example.com")
    _confirm_number(c, mobile)
    assert c.post("/api/v1/me/delete/send-code").status_code == 202
    assert c.post("/api/v1/me/delete", json={"code": latest_code(mobile)}).status_code == 200
    assert _google_answers(client(), "leaver@example.com").headers["location"] == "/login?google=confirm"


def test_only_paths_on_this_site_are_followed_after_google() -> None:
    user_id = make_user("Linked")
    c = client()
    _google_answers(c, "linked@example.com")
    _confirm_number(c, user_mobile(user_id))
    for unsafe in ("//evil.example", "https://evil.example", "/\\evil.example"):
        answer = _google_answers(client(), "linked@example.com", next_path=unsafe)
        assert answer.headers["location"] == "/login?google=signed_in"


def test_google_sign_in_is_hidden_and_refused_when_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "GOOGLE_SIGN_IN_PROVIDER", "off")
    get_google_sign_in.cache_clear()
    try:
        c = client()
        assert c.get("/api/v1/auth/google").json()["is_available"] is False
        assert c.get("/api/v1/auth/google/start", follow_redirects=False).status_code == 404
    finally:
        monkeypatch.undo()
        get_google_sign_in.cache_clear()


def test_sign_up_with_a_code_does_not_sign_in_an_owner() -> None:
    # AUTH-2: the sign-up endpoint signs in an existing number, but never staff by code alone.
    world = make_gym()
    mobile = user_mobile(world.owner_id)
    c = client()
    assert c.post("/api/v1/auth/otp/request", json={"mobile": mobile, "purpose": "signup"}).status_code == 202
    refused = c.post(
        "/api/v1/auth/signup",
        json={
            "mobile": mobile,
            "code": latest_code(mobile),
            "name": "Anyone",
            "date_of_birth": date(1990, 1, 1).isoformat(),
            "accepted_notice": True,
        },
    )
    assert refused.status_code == 403 and refused.json()["code"] == "password_required"
