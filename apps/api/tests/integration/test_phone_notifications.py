"""MSG-8 (proposed): a member's messages also pop up on the phones where they use the app."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.settings import get_settings
from app.integrations.messaging import OutgoingMessage
from app.integrations.push import get_push
from app.modules.identity import service as identity
from app.modules.messages import service as messages
from tests.factories import client, deliver_messages, make_user, user_mobile
from tests.integration.test_joining import joined_member, ready_gym


def turn_on(person: UUID, token: str) -> TestClient:
    """A phone the person is signed in on, with notifications turned on."""
    phone = client(person)
    answer = phone.put("/api/v1/me/push-token", json={"token": token})
    assert answer.status_code == 204, answer.text
    return phone


def pop_ups(token: str) -> list[dict[str, Any]]:
    return [m for m in deliver_messages() if m["channel"] == "app" and m["to"] == token]


def test_an_approval_pops_up_on_the_persons_phone_beside_the_whatsapp_message() -> None:
    gym = ready_gym()
    neha = make_user("Neha Kulkarni")
    turn_on(neha, "nehas-phone")
    joined_member(gym, neha)
    (pop_up,) = pop_ups("nehas-phone")
    assert (pop_up["title"], pop_up["text"]) == ("Iron House Gym", "Your request is approved. Your plan: 3 months.")
    assert pop_up["params"] == {"path": "/home", "gym_id": str(gym.gym_id)}
    # USR-4: the WhatsApp message is the one that counts, and goes out either way.
    assert [m["to"] for m in deliver_messages() if m["template"] == "join_approved"] == [user_mobile(neha)]


def test_a_message_that_is_tried_again_pops_up_once() -> None:
    gym = ready_gym()
    neha = make_user("Neha Kulkarni")
    member_id = UUID(joined_member(gym, neha))
    deliver_messages()  # The approval, before the phone is there to show it.
    turn_on(neha, "nehas-phone")
    # The fake WhatsApp refuses every number ending in 0000.
    delivery = messages.Delivery(
        member_id=member_id,
        message=OutgoingMessage("+919812340000", "trainer_request", {"name": "Neha", "trainer_name": "Asha"}),
        purpose="account",
        dedupe_key="request:1",
    )
    assert [messages.deliver(gym.gym_id, delivery) for _ in range(4)] == ["failed", "failed", "failed", "duplicate"]
    assert [p["text"] for p in pop_ups("nehas-phone")] == ["Asha would like to be your trainer. Tap to answer."]


@pytest.mark.parametrize("ending", ["signed out", "turned off", "someone else signed in", "not opened for months"])
def test_nothing_pops_up_on_a_phone_the_person_no_longer_uses(ending: str) -> None:
    gym = ready_gym()
    neha = make_user("Neha Kulkarni")
    phone = turn_on(neha, "a-phone")
    if ending == "signed out":
        assert phone.post("/api/v1/auth/logout").status_code == 200
    if ending == "turned off":
        assert phone.put("/api/v1/me/push-token", json={"token": None}).status_code == 204
    if ending == "someone else signed in":
        turn_on(make_user("Amit Shah"), "a-phone")
    if ending == "not opened for months":
        clock.freeze(clock.now() + timedelta(days=400))
    joined_member(gym, neha)
    assert pop_ups("a-phone") == []


def test_a_phone_that_no_longer_has_the_app_is_forgotten() -> None:
    gym = ready_gym()
    neha = make_user("Neha Kulkarni")
    turn_on(neha, "gone-phone")
    member_id = UUID(joined_member(gym, neha))
    with scoped_session(gym_id=gym.gym_id) as session:
        assert identity.phones_to_notify(session, member_id) == ["gone-phone"]
    deliver_messages()
    with scoped_session(gym_id=gym.gym_id) as session:
        assert identity.phones_to_notify(session, member_id) == []


def test_a_gym_cannot_reach_the_phones_of_another_gyms_member() -> None:
    gym, other = ready_gym(), ready_gym("other-gym", "Other Gym")
    neha = make_user("Neha Kulkarni")
    member_id = UUID(joined_member(gym, neha))
    turn_on(neha, "nehas-phone")
    with scoped_session(gym_id=other.gym_id) as session:
        assert identity.phones_to_notify(session, member_id) == []
    with scoped_session(gym_id=gym.gym_id) as session:
        assert identity.phones_to_notify(session, member_id) == ["nehas-phone"]


def test_messages_go_out_as_before_while_notifications_are_not_set_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "PUSH_PROVIDER", "off")
    get_push.cache_clear()
    try:
        gym = ready_gym()
        neha = make_user("Neha Kulkarni")
        turn_on(neha, "nehas-phone")
        joined_member(gym, neha)
        assert [m["to"] for m in deliver_messages() if m["template"] == "join_approved"] == [user_mobile(neha)]
        assert pop_ups("nehas-phone") == []
    finally:
        get_push.cache_clear()


def test_a_wrong_firebase_key_does_not_hold_up_the_messages(monkeypatch: pytest.MonkeyPatch) -> None:
    gym = ready_gym()
    neha = make_user("Neha Kulkarni")
    member_id = UUID(joined_member(gym, neha))
    turn_on(neha, "nehas-phone")
    monkeypatch.setattr(get_settings(), "PUSH_PROVIDER", "firebase")
    monkeypatch.setattr(get_settings(), "FIREBASE_SERVICE_ACCOUNT", "pasted badly")
    get_push.cache_clear()
    delivery = messages.Delivery(
        member_id=member_id,
        message=OutgoingMessage(
            "+919812345678",
            "trainer_request",
            {"name": "Neha", "trainer_name": "Asha", "gym_name": "Iron House Gym", "link": "/account"},
        ),
        purpose="account",
        dedupe_key="request:1",
    )
    try:
        # The reminders job sends one after another: an error here would stop the rest.
        assert messages.deliver(gym.gym_id, delivery) == "delivered"
    finally:
        get_push.cache_clear()
