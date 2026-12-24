"""Outgoing messages with a record each (MSG-5), sent once per dedupe key (rule 4)."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.ids import new_id
from app.core.monitoring import alert
from app.core.settings import get_settings
from app.integrations.messaging import OutgoingMessage, get_whatsapp
from app.integrations.messaging.templates import PAYMENT_TEMPLATES
from app.modules.messages import rules
from app.modules.messages.models import Message

Purpose = Literal["payment", "account", "promotional"]
MAX_ATTEMPTS = 3
DELIVERY_STATUSES = ("sent", "delivered", "read", "failed")


@dataclass(frozen=True)
class Delivery:
    member_id: UUID | None
    message: OutgoingMessage
    purpose: Purpose
    dedupe_key: str


def sending_hours_open(timezone: str) -> bool:
    """MSG-4: reminders go out between the configured hours in the gym's time zone."""
    settings = get_settings()
    now = clock.now()
    return rules.next_send_time(now, timezone, settings.MESSAGE_SEND_FROM_HOUR, settings.MESSAGE_SEND_UNTIL_HOUR) == now


def _claim(gym_id: UUID, delivery: Delivery) -> UUID | None:
    """Take the right to send this message, in its own committed transaction, so a crash
    after sending can never send it twice. Returns None if it was sent already or has
    failed too often. A crash between claim and send leaves it queued, unsent: for
    reminders, missing one is better than sending one twice."""
    if delivery.purpose == "payment" and delivery.message.template not in PAYMENT_TEMPLATES:
        raise ValueError(f"{delivery.message.template} is not a payment template")
    with scoped_session(gym_id=gym_id) as session:
        session.execute(
            insert(Message)
            .values(
                id=new_id(),
                gym_id=gym_id,
                member_id=delivery.member_id,
                to_mobile=delivery.message.to_mobile,
                template=delivery.message.template,
                purpose=delivery.purpose,
                dedupe_key=delivery.dedupe_key,
            )
            .on_conflict_do_nothing(index_elements=["gym_id", "dedupe_key"])
        )
        # Lock the row: two workers retrying the same key must not both send.
        row = session.scalars(
            select(Message).where(Message.gym_id == gym_id, Message.dedupe_key == delivery.dedupe_key).with_for_update()
        ).one()
        retryable = row.status == "failed" or (row.status == "queued" and row.attempts == 0)
        if not retryable or row.attempts >= MAX_ATTEMPTS:
            return None
        row.attempts += 1
        row.status = "queued"
        return row.id


def deliver(gym_id: UUID, delivery: Delivery) -> str:
    """Send one message once and record the result. Returns the message status, or
    "duplicate" when it was already sent. Never raises for a provider refusal."""
    message_id = _claim(gym_id, delivery)
    if message_id is None:
        return "duplicate"
    result = get_whatsapp().send(delivery.message)
    now = clock.now()
    with scoped_session(gym_id=gym_id) as session:
        row = session.get(Message, message_id)
        assert row is not None
        row.status = result.status
        row.provider_message_id = result.provider_message_id
        row.cost_paise = result.cost_paise
        row.error = result.error
        if result.status == "failed":
            row.failed_at = now
            if delivery.purpose == "payment":
                # NFR-9: a refusal at sending (an expired token, a template not approved)
                # usually hits every message, so the team hears once a day per gym.
                alert(f"payment-message:{gym_id}", f"payment messages are failing for gym {gym_id}: {result.error}")
        else:
            row.sent_at = now
            row.delivered_at = now if result.status == "delivered" else None
    return result.status


def record_delivery_report(
    session: Session, provider_message_id: str, status: str, error: str | None, at: datetime
) -> None:
    """A delivery report from WhatsApp (MSG-5). Reports carry no gym, so this goes
    through record_message_status(), which only moves a status forward."""
    if status not in DELIVERY_STATUSES:
        return
    session.execute(
        text("SELECT record_message_status(:pid, :status, :error, :at)"),
        {"pid": provider_message_id, "status": status, "error": error, "at": at},
    )


def list_messages(session: Session, gym_id: UUID, *, limit: int, before: datetime | None) -> list[dict[str, Any]]:
    """Newest first, for the owner's messages screen (MSG-5)."""
    query = select(Message).where(Message.gym_id == gym_id)
    if before is not None:
        query = query.where(Message.created_at < before)
    rows = session.scalars(query.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit))
    return [
        {
            "id": m.id,
            "member_id": m.member_id,
            "to_mobile": m.to_mobile,
            "template": m.template,
            "purpose": m.purpose,
            "status": m.status,
            "error": m.error,
            "created_at": m.created_at,
            "sent_at": m.sent_at,
            "delivered_at": m.delivered_at,
            "read_at": m.read_at,
        }
        for m in rows
    ]


def last_message_for(session: Session, gym_id: UUID, member_ids: list[UUID], template: str) -> dict[UUID, Message]:
    """The newest message of one template per member, for the call list."""
    if not member_ids:
        return {}
    rows = session.scalars(
        select(Message)
        .where(Message.gym_id == gym_id, Message.member_id.in_(member_ids), Message.template == template)
        .order_by(Message.created_at)
    )
    return {m.member_id: m for m in rows if m.member_id is not None}
