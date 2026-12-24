"""Gateway webhooks in Razorpay's shape. The fake gateway sends the same shape, so this
code runs in development and tests too.

Razorpay signs the raw body with HMAC-SHA256 and the webhook secret, as hex, in
X-Razorpay-Signature. Events may repeat and arrive out of order.
"""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.integrations.payments.base import GatewayPayment


@dataclass(frozen=True)
class LinkPaid:
    provider_link_id: str
    payment: GatewayPayment


@dataclass(frozen=True)
class LinkClosed:
    provider_link_id: str
    # expired or cancelled
    status: str


@dataclass(frozen=True)
class PaymentSettled:
    """A payment that is not from a link: an AutoPay approval or debit."""

    payment: GatewayPayment


@dataclass(frozen=True)
class TokenChanged:
    provider_token_id: str
    # active, paused, cancelled or rejected
    status: str


GatewayEvent = LinkPaid | LinkClosed | PaymentSettled | TokenChanged

TOKEN_STATUSES = {
    "token.confirmed": "active",
    "token.paused": "paused",
    "token.cancelled": "cancelled",
    "token.rejected": "rejected",
}


def sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def is_signed(body: bytes, signature: str, secret: str) -> bool:
    # An empty secret means no webhook is configured: nothing is accepted.
    return bool(secret) and hmac.compare_digest(sign(body, secret), signature)


def _notes(value: Any) -> dict[str, str]:
    # Razorpay sends notes as [] when there are none.
    return {str(k): str(v) for k, v in value.items()} if isinstance(value, dict) else {}


def payment_from(entity: dict[str, Any]) -> GatewayPayment:
    return GatewayPayment(
        id=str(entity["id"]),
        amount_paise=int(entity["amount"]),
        status=str(entity.get("status", "")),
        method=entity.get("method"),
        paid_at=datetime.fromtimestamp(int(entity["created_at"]), UTC),
        order_id=entity.get("order_id"),
        token_id=entity.get("token_id"),
        customer_id=entity.get("customer_id"),
        notes=_notes(entity.get("notes")),
        error=entity.get("error_description"),
    )


def parse_event(body: dict[str, Any]) -> GatewayEvent | None:
    """The one event in a webhook body, or None for kinds this system does not use."""
    kind = str(body.get("event", ""))
    payload = body.get("payload", {})
    if kind == "payment_link.paid":
        link = payload["payment_link"]["entity"]
        return LinkPaid(str(link["id"]), payment_from(payload["payment"]["entity"]))
    if kind in ("payment_link.expired", "payment_link.cancelled"):
        return LinkClosed(str(payload["payment_link"]["entity"]["id"]), kind.split(".")[1])
    if kind in ("payment.authorized", "payment.captured", "payment.failed"):
        return PaymentSettled(payment_from(payload["payment"]["entity"]))
    if kind in TOKEN_STATUSES:
        return TokenChanged(str(payload["token"]["entity"]["id"]), TOKEN_STATUSES[kind])
    return None
