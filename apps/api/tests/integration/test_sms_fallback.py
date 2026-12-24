"""MSG-6: a WhatsApp message that fails goes once by SMS. The message details are kept,
encrypted, only until the message is delivered or copied."""

from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import select

from app import worker
from app.core.clock import clock
from app.core.db import scoped_session
from app.core.settings import get_settings
from app.integrations.messaging import OutgoingMessage, SendResult, read_dev_inbox
from app.modules.identity import service as identity
from app.modules.messages import service as messages
from app.modules.messages.models import Message
from tests.factories import GymWorld, add_member, client, finish_setup, make_gym, next_mobile


class StubWhatsApp:
    channel = "whatsapp"

    def __init__(self, result: SendResult) -> None:
        self.result = result

    def send(self, message: OutgoingMessage) -> SendResult:
        return self.result


@pytest.fixture(autouse=True)
def sms_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "FEATURE_SMS_FALLBACK", True)


def ready_gym() -> GymWorld:
    gym = make_gym()
    finish_setup(gym)
    return gym


def receipt(member_id: object, mobile: str, key: str) -> messages.Delivery:
    params = {"name": "Rahul", "amount": "₹2,500", "gym_name": "Iron House Gym", "number": "IH-7", "link": "https://r"}
    return messages.Delivery(
        member_id=UUID(str(member_id)),
        message=OutgoingMessage(mobile, "receipt", params),
        purpose="payment",
        dedupe_key=key,
    )


def sms_sent() -> list[dict[str, Any]]:
    return [m for m in read_dev_inbox(get_settings().DEV_INBOX_PATH) if m["channel"] == "sms"]


def stored(gym: GymWorld) -> list[Message]:
    with scoped_session(gym_id=gym.gym_id) as session:
        rows = list(session.scalars(select(Message).where(Message.gym_id == gym.gym_id).order_by(Message.created_at)))
        session.expunge_all()
    return rows


def test_a_message_whatsapp_refuses_goes_once_by_sms_and_its_details_are_then_cleared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gym = ready_gym()
    mobile = next_mobile()
    member = add_member(gym, mobile=mobile)
    monkeypatch.setattr(messages, "get_whatsapp", lambda: StubWhatsApp(SendResult("failed", error="not on WhatsApp")))
    assert messages.deliver(gym.gym_id, receipt(member["id"], mobile, "receipt:1")) == "failed"
    assert stored(gym)[0].fallback_params is not None
    assert messages.send_sms_fallbacks(gym.gym_id) == 1
    assert messages.send_sms_fallbacks(gym.gym_id) == 0  # once
    (sms,) = sms_sent()
    assert sms["to"] == mobile and "Receipt IH-7" in sms["text"]
    original, copy = stored(gym)
    assert (original.channel, original.status, copy.channel, copy.status) == ("whatsapp", "failed", "sms", "delivered")
    assert original.fallback_params is None and copy.fallback_params is None
    # The SMS went instead: WhatsApp is not tried again for the same message.
    assert messages.deliver(gym.gym_id, receipt(member["id"], mobile, "receipt:1")) == "duplicate"


def test_a_failure_whatsapp_reports_later_also_goes_by_sms_but_a_delivered_message_does_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gym = ready_gym()
    late, fine = next_mobile(), next_mobile()
    late_member, fine_member = add_member(gym, mobile=late), add_member(gym, mobile=fine)
    stub = StubWhatsApp(SendResult("sent", provider_message_id="wamid-late"))
    monkeypatch.setattr(messages, "get_whatsapp", lambda: stub)
    messages.deliver(gym.gym_id, receipt(late_member["id"], late, "receipt:late"))
    stub.result = SendResult("sent", provider_message_id="wamid-fine")
    messages.deliver(gym.gym_id, receipt(fine_member["id"], fine, "receipt:fine"))
    with scoped_session() as session:  # delivery reports carry no gym
        messages.record_delivery_report(session, "wamid-late", "failed", "Message undeliverable", clock.now())
        messages.record_delivery_report(session, "wamid-fine", "delivered", None, clock.now())
    assert messages.send_sms_fallbacks(gym.gym_id) == 1
    assert [m["to"] for m in sms_sent()] == [late]
    assert all(row.fallback_params is None for row in stored(gym))


def test_with_sms_fallback_off_no_message_details_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "FEATURE_SMS_FALLBACK", False)
    gym = ready_gym()
    mobile = next_mobile()
    member = add_member(gym, mobile=mobile)
    monkeypatch.setattr(messages, "get_whatsapp", lambda: StubWhatsApp(SendResult("failed", error="refused")))
    messages.deliver(gym.gym_id, receipt(member["id"], mobile, "receipt:off"))
    assert stored(gym)[0].fallback_params is None
    assert messages.send_sms_fallbacks(gym.gym_id) == 0


def test_a_sign_in_code_whatsapp_refuses_is_sent_by_sms_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(identity, "get_whatsapp", lambda: StubWhatsApp(SendResult("failed", error="refused")))
    mobile = next_mobile()
    assert client().post("/api/v1/auth/otp/request", json={"mobile": mobile}).status_code == 202
    while worker.run_waiting_jobs():
        pass
    assert [(m["to"], m["template"]) for m in sms_sent()] == [(mobile, "login_code")]
