"""Development only, never in production: the inbox of every message the fake provider
'sent' (phase 1), and the fake gateway's checkout page (phase 12)."""

from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.errors import AppError, not_found
from app.core.settings import get_settings
from app.integrations.messaging import read_dev_inbox
from app.integrations.payments import GatewayError, get_fake_gateway
from app.integrations.payments.fake import OUTCOMES, FakeGateway
from app.modules.billing import service as billing

router = APIRouter(tags=["development"])


@router.get("/dev/inbox")
def dev_inbox() -> list[dict[str, Any]]:
    settings = get_settings()
    if settings.is_production or settings.MESSAGING_PROVIDER != "fake":
        raise not_found()
    return read_dev_inbox(settings.DEV_INBOX_PATH)


def _fake_gateway() -> FakeGateway:
    fake = get_fake_gateway()
    if get_settings().is_production or fake is None:
        raise not_found()
    return fake


class DevGatewayRecord(BaseModel):
    id: str
    kind: Literal["link", "mandate", "order"]
    amount_paise: int
    max_amount_paise: int | None
    description: str
    status: str
    outcomes: list[str]


class DevOutcome(BaseModel):
    outcome: Literal["pay", "expire", "approve", "reject", "cancel", "fail"]


class DevCompleted(BaseModel):
    next_url: str | None


@router.get("/dev/gateway/{record_id}", response_model=DevGatewayRecord)
def dev_gateway_record(record_id: str) -> DevGatewayRecord:
    """A link, AutoPay approval or debit at the fake gateway, for /dev/pay/{id}."""
    fake = _fake_gateway()
    try:
        record = fake.find(record_id)
    except GatewayError:
        raise not_found() from None
    return DevGatewayRecord(
        id=record["id"],
        kind=record["type"],
        amount_paise=record["amount"],
        max_amount_paise=record.get("max_amount"),
        description=record["description"],
        status=record["status"],
        outcomes=list(OUTCOMES[record["type"]]),
    )


@router.post("/dev/gateway/{record_id}/complete", response_model=DevCompleted)
def dev_gateway_complete(record_id: str, body: DevOutcome) -> DevCompleted:
    """Act as the member or their bank. The fake's signed webhooks then take the same
    way in as Razorpay's."""
    fake = _fake_gateway()
    try:
        webhooks, next_url = fake.complete(record_id, body.outcome)
    except GatewayError as exc:
        raise AppError("gateway_refused", str(exc), 409) from exc
    for webhook in webhooks:
        billing.receive_webhook(webhook.body, webhook.signature, webhook.event_id)
    return DevCompleted(next_url=next_url)
