"""Gateway webhooks in Razorpay's shape (B11, NFR-5): signature and parsing."""

import json

from app.integrations.payments import events

PAYMENT = {
    "id": "pay_29QQoUBi66xm2f",
    "entity": "payment",
    "amount": 250000,
    "currency": "INR",
    "status": "captured",
    "order_id": "order_9A33XWu170gUtm",
    "method": "upi",
    "notes": [],
    "created_at": 1767000000,
}


def body(event: str, **payload: object) -> dict[str, object]:
    return {"entity": "event", "event": event, "payload": {k: {"entity": v} for k, v in payload.items()}}


def test_only_a_body_signed_with_the_webhook_secret_is_accepted() -> None:
    raw = json.dumps(body("payment.captured", payment=PAYMENT)).encode()
    signature = events.sign(raw, "whsec")
    assert events.is_signed(raw, signature, "whsec")
    assert not events.is_signed(raw + b" ", signature, "whsec")
    assert not events.is_signed(raw, signature, "other")
    # No secret configured means no webhook at all, even with a matching empty-key signature.
    assert not events.is_signed(raw, events.sign(raw, ""), "")


def test_a_paid_link_carries_the_link_and_its_payment() -> None:
    event = events.parse_event(body("payment_link.paid", payment_link={"id": "plink_1"}, payment=PAYMENT))
    assert isinstance(event, events.LinkPaid)
    assert event.provider_link_id == "plink_1"
    assert (event.payment.id, event.payment.amount_paise, event.payment.method) == ("pay_29QQoUBi66xm2f", 250000, "upi")
    assert event.payment.notes == {}  # Razorpay sends [] when there are none
    assert event.payment.paid_at.timestamp() == 1767000000


def test_links_closing_payments_settling_and_tokens_changing_are_told_apart() -> None:
    expired = events.parse_event(body("payment_link.expired", payment_link={"id": "plink_2"}))
    assert expired == events.LinkClosed("plink_2", "expired")
    failed = events.parse_event(
        body("payment.failed", payment={**PAYMENT, "status": "failed", "error_description": "Bank declined"})
    )
    assert isinstance(failed, events.PaymentSettled) and failed.payment.error == "Bank declined"
    noted = events.parse_event(body("payment.captured", payment={**PAYMENT, "notes": {"debit_id": "d1"}}))
    assert isinstance(noted, events.PaymentSettled) and noted.payment.notes == {"debit_id": "d1"}
    for kind, status in (("confirmed", "active"), ("paused", "paused"), ("cancelled", "cancelled")):
        token = events.parse_event(body(f"token.{kind}", token={"id": "token_1"}))
        assert token == events.TokenChanged("token_1", status)
    assert events.parse_event(body("order.paid", order={"id": "order_1"})) is None
