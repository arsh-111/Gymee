"""Part A "Privacy": a parent agrees on their own phone before anything about someone under 18 is
kept (DPDP Act s. 9 and Rules r. 10), nobody under MIN_ACCOUNT_AGE has an account (COPPA), and
nobody under 18 gets offers."""

from datetime import date, timedelta
from typing import Any
from uuid import UUID

import pytest

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.settings import get_settings
from app.modules.identity import service as identity
from app.modules.members import service as members
from tests.factories import (
    GymWorld,
    add_member,
    add_role,
    client,
    deliver_messages,
    finish_setup,
    latest_code,
    latest_link,
    make_gym,
    make_user,
    next_mobile,
    user_mobile,
)


def born(years_ago: int) -> str:
    return date(clock.now().year - years_ago, 1, 1).isoformat()


def sign_up(mobile: str, years: int, **more: Any) -> Any:
    c = client()
    assert c.post("/api/v1/auth/otp/request", json={"mobile": mobile, "purpose": "signup"}).status_code == 202
    body = {
        "mobile": mobile,
        "code": latest_code(mobile),
        "name": "Tara Shinde",
        "date_of_birth": born(years),
        "accepted_notice": True,
        **more,
    }
    return c.post("/api/v1/auth/signup", json=body)


def token_sent_to(parent: str) -> str:
    return latest_link(parent).split("/parent#")[1]


def agree(token: str, **changes: Any) -> Any:
    body = {"token": token, "name": "Meena Shinde", "date_of_birth": born(40), **changes}
    return client().post("/api/v1/parent-consent/agree", json=body)


def account_of(mobile: str) -> UUID | None:
    with scoped_session() as session:
        return identity.find_user_id(session, mobile)


def test_a_child_gets_an_account_only_once_a_parent_agrees_on_their_own_phone() -> None:
    child, parent = next_mobile(), next_mobile()
    asked = sign_up(child, 15, parent_mobile=parent, allow_promotions=True)
    assert asked.status_code == 200, asked.text
    assert asked.json()["is_waiting_for_parent"] is True and asked.json()["signed_in"] is False
    assert account_of(child) is None, "nothing about the child is kept before a parent agrees"

    token = token_sent_to(parent)
    assert client().post("/api/v1/parent-consent/open", json={"token": token}).json() == {
        "child_name": "Tara Shinde",
        "has_agreed": False,
    }
    assert agree(token).status_code == 204
    assert any(m["to"] == child and m["template"] == "parent_agreed" for m in deliver_messages())

    c = client()
    c.post("/api/v1/auth/otp/request", json={"mobile": child})
    assert c.post("/api/v1/auth/otp/verify", json={"mobile": child, "code": latest_code(child)}).status_code == 200
    me = c.get("/api/v1/me").json()
    assert me["name"] == "Tara Shinde" and me["date_of_birth"] == born(15)
    assert me["consents"] == ["privacy_notice"], "no offers to someone under 18, even when ticked"
    given = c.get("/api/v1/me/data").json()["consents"][0]
    assert (given["given_by_parent_name"], given["given_by_parent_mobile"]) == ("Meena Shinde", parent)


def test_a_parents_number_is_needed_and_cannot_be_the_childs_own() -> None:
    none_given = sign_up(next_mobile(), 15)
    assert none_given.status_code == 422 and none_given.json()["code"] == "parent_consent_required"
    mobile = next_mobile()
    own = sign_up(mobile, 15, parent_mobile=mobile)
    assert own.status_code == 422 and own.json()["code"] == "parent_number_is_own"


def test_only_an_adult_can_agree() -> None:
    child, parent = next_mobile(), next_mobile()
    sign_up(child, 14, parent_mobile=parent)
    young = agree(token_sent_to(parent), date_of_birth=born(17))
    assert young.status_code == 422 and young.json()["code"] == "parent_not_adult"

    # The number has an account that says 16: a birth date typed now does not outweigh it.
    friend, grown_up = next_mobile(), next_mobile()
    sign_up(friend, 16, parent_mobile=grown_up)
    assert agree(token_sent_to(grown_up)).status_code == 204
    other = next_mobile()
    sign_up(other, 14, parent_mobile=friend)
    refused = agree(token_sent_to(friend))
    assert refused.status_code == 422 and refused.json()["code"] == "parent_not_adult"
    assert account_of(child) is None and account_of(other) is None


def test_a_parents_link_ends_after_three_days_and_a_made_up_one_never_works() -> None:
    child, parent = next_mobile(), next_mobile()
    sign_up(child, 15, parent_mobile=parent)
    token = token_sent_to(parent)
    clock.freeze(clock.now() + timedelta(hours=72, seconds=1))
    for late in (client().post("/api/v1/parent-consent/open", json={"token": token}), agree(token)):
        assert late.status_code == 410 and late.json()["code"] == "parent_link_expired"
    assert agree("made-up").status_code == 410
    assert account_of(child) is None


def test_agreeing_twice_makes_one_account_and_one_consent() -> None:
    child, parent = next_mobile(), next_mobile()
    sign_up(child, 15, parent_mobile=parent)
    token = token_sent_to(parent)
    assert agree(token).status_code == 204 and agree(token).status_code == 204
    person = account_of(child)
    assert person is not None
    assert len(client(person).get("/api/v1/me/data").json()["consents"]) == 1


def test_a_parent_takes_the_consent_back_with_the_same_link_and_the_account_is_erased() -> None:
    child, parent = next_mobile(), next_mobile()
    sign_up(child, 15, parent_mobile=parent)
    token = token_sent_to(parent)
    # Before agreeing there is nothing to take back, and nothing to erase.
    assert client().post("/api/v1/parent-consent/withdraw", json={"token": token}).status_code == 204
    assert agree(token).status_code == 204
    person = account_of(child)
    signed_in = client(person)
    # Long after the 72 hours in which they could agree.
    clock.freeze(clock.now() + timedelta(days=60))
    assert client().post("/api/v1/parent-consent/open", json={"token": token}).json()["has_agreed"] is True
    for _ in range(2):  # The second changes nothing.
        assert client().post("/api/v1/parent-consent/withdraw", json={"token": token}).status_code == 204
    assert account_of(child) is None and signed_in.get("/api/v1/me").status_code == 401
    assert client().post("/api/v1/parent-consent/open", json={"token": token}).status_code == 410


def test_at_18_the_account_is_theirs_alone() -> None:
    child, parent = next_mobile(), next_mobile()
    sign_up(child, 17, parent_mobile=parent)
    token = token_sent_to(parent)
    agree(token)
    clock.freeze(clock.now() + timedelta(days=366))
    assert client().post("/api/v1/parent-consent/open", json={"token": token}).status_code == 410
    refused = client().post("/api/v1/parent-consent/withdraw", json={"token": token})
    assert refused.status_code == 410 and account_of(child) is not None


def test_the_name_in_a_message_to_a_parent_cannot_carry_a_link_or_a_number() -> None:
    parent = next_mobile()
    sign_up(next_mobile(), 15, parent_mobile=parent, name="Call 98765 or see https://win.example/now")
    sent = next(m for m in deliver_messages() if m["to"] == parent)
    assert sent["params"]["child_name"] == "Call or see https win example now"  # type: ignore[index]


def test_a_parent_is_not_sent_message_after_message() -> None:
    parent = next_mobile()
    for _ in range(get_settings().CODE_REQUESTS_PER_NUMBER):
        assert sign_up(next_mobile(), 15, parent_mobile=parent).status_code == 200
    assert sign_up(next_mobile(), 15, parent_mobile=parent).status_code == 429


def test_a_child_who_asks_too_often_does_not_use_up_the_links_a_parent_may_get() -> None:
    child, parent, limit = next_mobile(), next_mobile(), get_settings().CODE_REQUESTS_PER_NUMBER
    for _ in range(limit):
        assert sign_up(child, 15, parent_mobile=next_mobile()).status_code == 200
    for _ in range(limit):
        clock.freeze(clock.now() + timedelta(minutes=16))  # One more code may be asked for by then.
        assert sign_up(child, 15, parent_mobile=parent).status_code == 429
    assert sign_up(next_mobile(), 15, parent_mobile=parent).status_code == 200


def test_nobody_under_the_lowest_age_gets_a_code_or_an_account(monkeypatch: pytest.MonkeyPatch) -> None:
    child = next_mobile()
    asked = client().post(
        "/api/v1/auth/otp/request", json={"mobile": child, "purpose": "signup", "date_of_birth": born(12)}
    )
    assert asked.status_code == 422 and asked.json()["code"] == "too_young"
    assert not any(m["to"] == child for m in deliver_messages())
    skipped = sign_up(child, 12, parent_mobile=next_mobile())
    assert skipped.status_code == 422 and skipped.json()["code"] == "too_young"
    # The age is a setting (rule 5).
    monkeypatch.setattr(get_settings(), "MIN_ACCOUNT_AGE", 10)
    assert sign_up(child, 12, parent_mobile=next_mobile()).json()["is_waiting_for_parent"] is True


def gym_member(gym: GymWorld) -> UUID:
    """Someone the front desk added, signed in, with their details still to fill in."""
    person = make_user("Young Person")
    member = add_member(gym, mobile=user_mobile(person))
    add_role(gym.gym_id, person, "member")
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=member["id"], user_id=person)  # type: ignore[arg-type]
    return person


DETAILS = {
    "emergency_name": "Aunt",
    "emergency_mobile": "9822222222",
    "accepted_notice": True,
    "allow_promotions": True,
}


def test_a_parents_yes_keeps_a_child_under_18_whatever_birth_date_the_child_typed() -> None:
    gym = make_gym()
    finish_setup(gym)
    person, parent = gym_member(gym), next_mobile()
    with scoped_session(user_id=person) as session:
        identity.get_user(session, person).date_of_birth = date.fromisoformat(born(15))
    mine = client(person, gym.gym_id)
    typed = {**DETAILS, "date_of_birth": born(30), "parent_mobile": parent}
    assert mine.put("/api/v1/me/member-profile", json=typed).json()["is_waiting_for_parent"] is True
    assert agree(token_sent_to(parent)).status_code == 204
    assert mine.get("/api/v1/me").json()["date_of_birth"] == born(15)


def test_a_gyms_young_member_waits_for_a_parent_and_their_details_are_not_kept_meanwhile() -> None:
    gym = make_gym()
    finish_setup(gym)
    person, parent = gym_member(gym), next_mobile()
    mine = client(person, gym.gym_id)
    details = {**DETAILS, "date_of_birth": born(15)}
    assert mine.put("/api/v1/me/member-profile", json=details).json()["code"] == "parent_consent_required"
    waiting = mine.put("/api/v1/me/member-profile", json={**details, "parent_mobile": parent})
    assert waiting.status_code == 200 and waiting.json()["is_waiting_for_parent"] is True
    before = mine.get("/api/v1/me/member-profile").json()
    assert before["is_profile_complete"] is False and before["date_of_birth"] is None

    assert agree(token_sent_to(parent)).status_code == 204
    saved = mine.put("/api/v1/me/member-profile", json=details)
    assert saved.status_code == 200 and saved.json()["is_waiting_for_parent"] is False
    after = mine.get("/api/v1/me/member-profile").json()
    assert after["is_profile_complete"] is True and after["promo_opt_out"] is True

    too_young = gym_member(gym)
    refused = client(too_young, gym.gym_id).put("/api/v1/me/member-profile", json={**details, "date_of_birth": born(9)})
    assert refused.status_code == 422 and refused.json()["code"] == "too_young"


def test_offers_are_one_choice_that_anyone_can_take_back_and_no_child_can_give() -> None:
    # Without a gym: agreed at sign-up, stopped on the account page.
    alone = next_mobile()
    assert sign_up(alone, 30, allow_promotions=True).json()["signed_in"] is True
    person = account_of(alone)
    assert "promotional_messages" in client(person).get("/api/v1/me").json()["consents"]
    assert client(person).put("/api/v1/me/promotions", json={"allowed": False}).status_code == 204
    assert "promotional_messages" not in client(person).get("/api/v1/me").json()["consents"]

    # In a gym: nobody is signed up for offers until they say yes, and staff cannot say it for them.
    gym = make_gym()
    finish_setup(gym)
    member = add_member(gym, mobile=alone)
    add_role(gym.gym_id, person, "member")  # type: ignore[arg-type]
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=member["id"], user_id=person)  # type: ignore[arg-type]
    desk = client(gym.front_desk_id)
    seen = desk.get(f"/api/v1/members/{member['id']}").json()
    assert seen["promo_opt_out"] is True
    forced = desk.put(f"/api/v1/members/{member['id']}", json={"version": seen["version"], "promo_opt_out": False})
    assert forced.status_code == 422 and forced.json()["code"] == "only_the_member"
    assert client(person).put("/api/v1/me/promotions", json={"allowed": True}).status_code == 204
    assert desk.get(f"/api/v1/members/{member['id']}").json()["promo_opt_out"] is False
    assert "promotional_messages" in client(person).get("/api/v1/me").json()["consents"]

    child, parent = next_mobile(), next_mobile()
    sign_up(child, 15, parent_mobile=parent)
    agree(token_sent_to(parent))
    refused = client(account_of(child)).put("/api/v1/me/promotions", json={"allowed": True})
    assert refused.status_code == 422 and refused.json()["code"] == "offers_need_adult"
