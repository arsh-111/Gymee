"""Outgoing messages with a record each (MSG-5), sent once per dedupe key (rule 4)."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, cast
from uuid import UUID

from sqlalchemy import or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.crypto import decrypt, encrypt
from app.core.db import scoped_session
from app.core.ids import new_id
from app.core.monitoring import alert
from app.core.outbox import enqueue
from app.core.settings import get_settings
from app.integrations.messaging import MessagingProvider, OutgoingMessage, get_sms, get_whatsapp
from app.integrations.messaging.templates import PAYMENT_TEMPLATES, POP_UPS
from app.integrations.push import Notification, get_push
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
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


def notify_member(
    session: Session,
    *,
    gym_id: UUID,
    member_id: UUID,
    mobile: str,
    name: str,
    template: str,
    params: dict[str, Any],
    dedupe_key: str,
    purpose: str = "account",
) -> None:
    """Queue one WhatsApp notice to a member in the caller's transaction (USR-4, TRN-3, TRN-7,
    TRN-12, APP-6). The worker sends it, never the request (B3). The same `dedupe_key` is
    sent once however often it is queued."""
    enqueue(
        session,
        "messages.notify_member",
        {
            "member_id": str(member_id),
            "to_mobile": mobile,
            "template": template,
            "params": {"name": name, "gym_name": gyms.get_gym(session, gym_id).name, **params},
            "dedupe_key": dedupe_key,
            "purpose": purpose,
        },
        gym_id=gym_id,
        dedupe_key=f"notice:{dedupe_key}",
    )


def sending_hours_open(timezone: str) -> bool:
    """MSG-4: reminders go out between the configured hours in the gym's time zone."""
    settings = get_settings()
    now = clock.now()
    return rules.next_send_time(now, timezone, settings.MESSAGE_SEND_FROM_HOUR, settings.MESSAGE_SEND_UNTIL_HOUR) == now


Channel = Literal["whatsapp", "sms"]


def _claim(gym_id: UUID, delivery: Delivery, channel: Channel) -> UUID | None:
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
                channel=channel,
                fallback_params=_fallback_params(delivery, channel),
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


def _fallback_params(delivery: Delivery, channel: Channel) -> str | None:
    """MSG-6: the details an SMS copy needs, encrypted, kept only while it may be needed."""
    if channel != "whatsapp" or not get_settings().FEATURE_SMS_FALLBACK:
        return None
    return encrypt(json.dumps(delivery.message.params))


def deliver(gym_id: UUID, delivery: Delivery, *, channel: Channel = "whatsapp") -> str:
    """Send one message once and record the result. Returns the message status, or
    "duplicate" when it was already sent. Never raises for a provider refusal. The first
    try also pops up on the member's phones (MSG-8)."""
    message_id = _claim(gym_id, delivery, channel)
    if message_id is None:
        return "duplicate"
    provider: MessagingProvider = get_sms() if channel == "sms" else get_whatsapp()
    result = provider.send(delivery.message)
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
        is_first_try = row.attempts == 1 and channel == "whatsapp"
    if is_first_try:
        try:
            _pop_up(gym_id, delivery)
        except Exception as exc:
            # The message itself is sent. A wrong Firebase key must not stop the ones after it.
            alert("phone-notifications", f"phone notifications are failing: {exc!r}")
    return result.status


def _pop_up(gym_id: UUID, delivery: Delivery) -> None:
    """MSG-8: show the message on the phones where the member uses the app. The WhatsApp
    message is the one that counts, so a phone that misses this is not tried again."""
    provider = get_push()
    wording = POP_UPS.get(delivery.message.template)
    if provider is None or wording is None or delivery.member_id is None:
        return
    with scoped_session(gym_id=gym_id) as session:
        phones = identity.phones_to_notify(session, delivery.member_id)
    text, path = wording
    params = delivery.message.params
    notification = Notification(
        title=params.get("gym_name", get_settings().APP_NAME),
        body=text.format_map(params),
        path=path,
        gym_id=str(gym_id),
    )
    for phone in phones:
        if not provider.send(phone, notification):
            with scoped_session(gym_id=gym_id) as session:
                identity.set_push_token(session, None, phone)


def send_sms_fallbacks(gym_id: UUID) -> int:
    """MSG-6: a WhatsApp message that failed, at sending or in a later delivery report,
    goes once more by SMS. The job runs every minute, so the copy keeps the original's
    sending hours. Details are cleared once delivered, copied, or SMS_FALLBACK_HOURS old.
    Returns how many copies were sent."""
    cutoff = clock.now() - timedelta(hours=get_settings().SMS_FALLBACK_HOURS)
    with scoped_session(gym_id=gym_id) as session:
        session.execute(
            update(Message)
            .where(
                Message.gym_id == gym_id,
                Message.fallback_params.is_not(None),
                or_(Message.status.in_(("delivered", "read")), Message.created_at < cutoff),
            )
            .values(fallback_params=None)
        )
        failed = session.scalars(
            select(Message.id).where(
                Message.gym_id == gym_id, Message.fallback_params.is_not(None), Message.status == "failed"
            )
        ).all()
    return sum(_send_sms_copy(gym_id, message_id) for message_id in failed)


def _send_sms_copy(gym_id: UUID, message_id: UUID) -> bool:
    with scoped_session(gym_id=gym_id) as session:
        original = session.get(Message, message_id, with_for_update=True)
        if original is None or original.fallback_params is None or original.status != "failed":
            return False
        params = json.loads(decrypt(original.fallback_params) or "{}")
        original.fallback_params = None
        # The SMS goes instead: WhatsApp is not tried again for this message.
        original.attempts = MAX_ATTEMPTS
        delivery = Delivery(
            member_id=original.member_id,
            message=OutgoingMessage(original.to_mobile, original.template, params),
            # The table's check constraint holds purpose to the Purpose values.
            purpose=cast(Purpose, original.purpose),
            dedupe_key=f"sms:{original.id}",
        )
    return deliver(gym_id, delivery, channel="sms") not in ("duplicate", "failed")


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


def messages_to(session: Session, gym_id: UUID, member_id: UUID) -> list[dict[str, Any]]:
    """The messages a gym sent one member, oldest first, for their data download (USR-15)."""
    rows = session.scalars(
        select(Message).where(Message.gym_id == gym_id, Message.member_id == member_id).order_by(Message.created_at)
    )
    return [
        {"sent_at": m.sent_at, "about": m.template, "by": m.channel, "to": m.to_mobile, "status": m.status}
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
