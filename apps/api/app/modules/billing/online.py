"""Online payments: links (PAY-6), UPI AutoPay (PAY-7), gateway webhooks and the daily
comparison with the gateway (NFR-5, B11).

Money from the gateway is recorded through record_payment, so it follows the rules of a
payment taken at the desk: flagged when it pays twice, a receipt every time. A payment
counts only on the gateway's signed word, never on what the member's screen says.
"""

import json
from dataclasses import replace
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.crypto import decrypt
from app.core.db import scoped_session
from app.core.errors import AppError, conflict, not_found
from app.core.features import features_for
from app.core.ids import new_id
from app.core.logging import get_logger
from app.core.money import format_rupees
from app.core.monitoring import alert
from app.core.outbox import enqueue
from app.core.settings import get_settings
from app.integrations.messaging.base import OutgoingMessage
from app.integrations.payments import (
    Customer,
    DebitRequest,
    GatewayError,
    GatewayPayment,
    LinkRequest,
    MandateRequest,
    get_gateway,
)
from app.integrations.payments import events as gateway_events
from app.modules.audit import service as audit
from app.modules.billing import service as billing
from app.modules.billing.models import Mandate, MandateDebit, Payment, PaymentLink
from app.modules.gyms import service as gyms
from app.modules.members import service as members
from app.modules.members.events import MemberLeft, on_member_left
from app.modules.messages import service as messages

log = get_logger(__name__)
OPEN_MANDATE = ("pending", "active", "paused")
# A link this close to expiring is not handed out again.
LINK_REUSE_MARGIN = timedelta(minutes=15)
# The daily comparison looks back this far, so a day the worker was down is covered.
COMPARISON_DAYS = 3
# A debit claimed but never sent to the gateway (a crash) is given up after this.
UNSENT_DEBIT_AGE = timedelta(days=1)


def _require(gym_id: UUID, feature: str) -> None:
    if not features_for(gym_id)[feature]:
        raise conflict("feature_off", "Online payments are not available at this gym.")


def _customer(member: Any) -> Customer:
    return Customer(name=member.name, mobile=member.mobile, email=get_settings().PAYMENTS_CUSTOMER_EMAIL)


# --- Payment links (PAY-6) ----------------------------------------------------------


def payment_link_for(session: Session, gym_id: UUID, member_id: UUID, *, created_by: UUID | None) -> PaymentLink:
    """A link for what the member owes now, worked out here and never taken from the
    caller. Asking again while a link for the same amount is open returns it (rule 4).
    Raises 409 feature_off, member_removed or nothing_owed, and 502 gateway_unavailable."""
    member = members.get_member(session, gym_id, member_id)  # 404 first: another gym's member
    _require(gym_id, "online_payments")
    if member.is_removed:
        raise conflict("member_removed", "Restore this member first.")
    amount = billing.amount_due_now(session, gym_id, member_id)
    if amount <= 0:
        raise conflict("nothing_owed", "Nothing is owed right now.")
    now = clock.now()
    open_link = session.scalars(
        select(PaymentLink)
        .where(
            PaymentLink.gym_id == gym_id,
            PaymentLink.member_id == member_id,
            PaymentLink.status == "created",
            PaymentLink.amount_paise == amount,
            PaymentLink.expires_at > now + LINK_REUSE_MARGIN,
        )
        .order_by(PaymentLink.created_at.desc())
    ).first()
    if open_link is not None:
        return open_link
    link_id, expires_at = new_id(), now + timedelta(hours=get_settings().PAYMENT_LINK_HOURS)
    gym = gyms.get_gym(session, gym_id)
    try:
        created = get_gateway().create_link(
            LinkRequest(
                reference=str(link_id),
                amount_paise=amount,
                description=f"{gym.name} membership fee",
                customer=_customer(member),
                notes={"gym_id": str(gym_id), "member_id": str(member_id), "link_id": str(link_id)},
                expires_at=expires_at,
                callback_url=get_settings().APP_BASE_URL.rstrip("/") + "/fees?paid=1",
            )
        )
    except GatewayError as exc:
        log.warning("payment link refused by the gateway: %s", exc)
        raise AppError(
            "gateway_unavailable", "Online payment is not available right now. Try again, or pay at the desk.", 502
        ) from exc
    link = PaymentLink(
        id=link_id,
        gym_id=gym_id,
        member_id=member_id,
        amount_paise=amount,
        provider_link_id=created.provider_link_id,
        url=created.url,
        status="created",
        expires_at=expires_at,
        created_by=created_by,
        created_at=now,
    )
    session.add(link)
    session.flush()
    return link


def send_payment_link(session: Session, gym_id: UUID, member_id: UUID, actor_user_id: UUID) -> PaymentLink:
    """PAY-6: staff send the member a link by WhatsApp. Sending twice for the same link
    sends one message. Raises as payment_link_for."""
    link = payment_link_for(session, gym_id, member_id, created_by=actor_user_id)
    _queue_link_message(session, gym_id, link, "payment_link")
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_user_id,
        action="payment_link.sent",
        entity="member",
        entity_id=member_id,
        after={"link_id": link.id, "amount_paise": link.amount_paise},
    )
    return link


def _queue_link_message(session: Session, gym_id: UUID, link: PaymentLink, template: str) -> None:
    enqueue(
        session,
        "billing.send_payment_link",
        {"link_id": str(link.id), "template": template},
        gym_id=gym_id,
        dedupe_key=f"link-message:{link.id}",
    )


def send_payment_link_job(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    """Worker job: the WhatsApp message carrying a link, unless it was paid meanwhile."""
    assert gym_id is not None
    with scoped_session(gym_id=gym_id) as session:
        link = session.get(PaymentLink, UUID(payload["link_id"]))
        if link is None or link.status != "created":
            return
        member = members.get_member(session, gym_id, link.member_id)
        gym_name = gyms.get_gym(session, gym_id).name
        delivery = messages.Delivery(
            member_id=member.id,
            message=OutgoingMessage(
                member.mobile,
                payload["template"],
                {
                    "name": member.name,
                    "amount": format_rupees(link.amount_paise),
                    "gym_name": gym_name,
                    "link": link.url,
                },
            ),
            purpose="payment",
            dedupe_key=f"payment-link:{link.id}",
        )
    messages.deliver(gym_id, delivery)


# --- UPI AutoPay (PAY-7) ------------------------------------------------------------


def _open_mandate(session: Session, gym_id: UUID, member_id: UUID) -> Mandate | None:
    return session.scalars(
        select(Mandate)
        .where(Mandate.gym_id == gym_id, Mandate.member_id == member_id, Mandate.status.in_(OPEN_MANDATE))
        .with_for_update()
    ).first()


def _end_mandate(session: Session, mandate: Mandate, status: str, reason: str) -> None:
    """Debits stop the moment this commits. An approved mandate is also cancelled at the
    gateway, by a job that retries until the gateway accepts."""
    mandate.status = status
    mandate.ended_at = clock.now()
    mandate.end_reason = reason
    if mandate.provider_token_id:
        enqueue(
            session,
            "billing.cancel_mandate",
            {"mandate_id": str(mandate.id)},
            gym_id=mandate.gym_id,
            dedupe_key=f"mandate-cancel:{mandate.id}",
        )


def start_autopay(session: Session, gym_id: UUID, member_id: UUID, user_id: UUID) -> Mandate:
    """The member turns AutoPay on for their plan's current fee. Returns the approval
    already open for that fee, or a new one; an approval for an old fee is replaced, as a
    new fee is never debited without the member's approval (Part A, plans).
    Raises 409 feature_off, member_removed or no_plan, and 502 gateway_unavailable."""
    _require(gym_id, "autopay")
    member = members.lock_member(session, gym_id, member_id)
    if member.is_removed:
        raise conflict("member_removed", "Restore this member first.")
    fee = billing.renewal_fee(session, gym_id, member_id)
    if not fee:
        raise conflict("no_plan", "AutoPay needs a plan with a fee.")
    now = clock.now()
    current = _open_mandate(session, gym_id, member_id)
    if (
        current is not None
        and current.amount_paise == fee
        and (current.status != "pending" or current.approval_expires_at > now + LINK_REUSE_MARGIN)
    ):
        return current
    if current is not None:
        _end_mandate(session, current, "cancelled", "replaced")
        session.flush()
    mandate_id, expires_at = new_id(), now + timedelta(hours=get_settings().PAYMENT_LINK_HOURS)
    gym = gyms.get_gym(session, gym_id)
    try:
        created = get_gateway().create_mandate(
            MandateRequest(
                reference=str(mandate_id),
                max_amount_paise=fee,
                description=f"{gym.name} membership AutoPay",
                customer=_customer(member),
                notes={"gym_id": str(gym_id), "member_id": str(member_id), "mandate_id": str(mandate_id)},
                expires_at=expires_at,
            )
        )
    except GatewayError as exc:
        log.warning("AutoPay approval refused by the gateway: %s", exc)
        raise AppError("gateway_unavailable", "AutoPay is not available right now. Try again later.", 502) from exc
    mandate = Mandate(
        id=mandate_id,
        gym_id=gym_id,
        member_id=member_id,
        amount_paise=fee,
        status="pending",
        approval_url=created.url,
        provider_request_id=created.provider_request_id,
        provider_order_id=created.provider_order_id,
        provider_customer_id=created.provider_customer_id,
        approval_expires_at=expires_at,
        created_by=user_id,
        created_at=now,
    )
    session.add(mandate)
    session.flush()
    return mandate


def stop_autopay(session: Session, gym_id: UUID, member_id: UUID, mandate_id: UUID) -> Mandate:
    """The member turns AutoPay off. Turning it off twice changes nothing.
    Raises 404 for a mandate that is not this member's."""
    mandate = session.scalars(
        select(Mandate)
        .where(Mandate.id == mandate_id, Mandate.gym_id == gym_id, Mandate.member_id == member_id)
        .with_for_update()
    ).first()
    if mandate is None:
        raise not_found("mandate")
    if mandate.status in OPEN_MANDATE:
        _end_mandate(session, mandate, "cancelled", "member")
    return mandate


@on_member_left
def _cancel_autopay_on_leaving(session: Session, event: MemberLeft) -> None:
    """USR-8: leaving the gym cancels AutoPay."""
    mandate = _open_mandate(session, event.gym_id, event.member_id)
    if mandate is not None:
        _end_mandate(session, mandate, "cancelled", "left_gym")


def cancel_mandate_job(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    """Worker job: cancel at the gateway. Raises on refusal, so the job retries."""
    assert gym_id is not None
    with scoped_session(gym_id=gym_id) as session:
        mandate = session.get(Mandate, UUID(payload["mandate_id"]))
        if mandate is None or mandate.provider_token_id is None:
            return
        customer_id, token_id = mandate.provider_customer_id, mandate.provider_token_id
    get_gateway().cancel_mandate(customer_id, token_id)


def autopay_view(session: Session, gym_id: UUID, member_id: UUID) -> dict[str, Any] | None:
    """The member's latest AutoPay, for the fees page and the staff member page."""
    mandate = session.scalars(
        select(Mandate)
        .where(Mandate.gym_id == gym_id, Mandate.member_id == member_id)
        .order_by(Mandate.created_at.desc())
    ).first()
    if mandate is None:
        return None
    fee = billing.renewal_fee(session, gym_id, member_id)
    is_waiting = mandate.status == "pending" and mandate.approval_expires_at > clock.now()
    return {
        "id": mandate.id,
        "status": "expired" if mandate.status == "pending" and not is_waiting else mandate.status,
        "amount_paise": mandate.amount_paise,
        "fee_paise": fee,
        "approval_url": mandate.approval_url if is_waiting else None,
        # Part A: a changed fee waits for the member's approval of the new amount.
        "needs_new_approval": mandate.status in ("active", "paused")
        and fee is not None
        and fee != mandate.amount_paise,
    }


# --- AutoPay debits -----------------------------------------------------------------


def debits_due(session: Session, gym_id: UUID) -> list[tuple[UUID, date]]:
    """Active mandates whose renewal falls due within AUTOPAY_DEBIT_DAYS_BEFORE days, at
    the fee the member approved (see billing.autopay_due_date for what is skipped)."""
    facts = members.gym_facts(session, gym_id)
    days_before = timedelta(days=get_settings().AUTOPAY_DEBIT_DAYS_BEFORE)
    found = []
    for mandate in session.scalars(select(Mandate).where(Mandate.gym_id == gym_id, Mandate.status == "active")):
        due_on = billing.autopay_due_date(session, gym_id, mandate, facts.timezone)
        if due_on is not None and facts.today >= due_on - days_before:
            found.append((mandate.id, due_on))
    return found


def request_debit(gym_id: UUID, mandate_id: UUID, due_on: date) -> str:
    """Ask the gateway for one debit. Claimed in its own transaction first, so a crash
    or a second worker can never ask twice (rule 4): a debit whose answer is lost is
    given up later and the member pays by link instead. Returns what happened."""
    with scoped_session(gym_id=gym_id) as session:
        mandate = session.get(Mandate, mandate_id)
        if mandate is None or mandate.status != "active" or mandate.provider_token_id is None:
            return "not_active"
        debit_id = new_id()
        claimed = session.execute(
            insert(MandateDebit)
            .values(
                id=debit_id,
                gym_id=gym_id,
                mandate_id=mandate_id,
                member_id=mandate.member_id,
                due_on=due_on,
                amount_paise=mandate.amount_paise,
                status="requesting",
            )
            .on_conflict_do_nothing(index_elements=["mandate_id", "due_on"])
            .returning(MandateDebit.id)
        ).first()
        if claimed is None:
            return "already_requested"
        member = members.get_member(session, gym_id, mandate.member_id)
        gym_name = gyms.get_gym(session, gym_id).name
        request = DebitRequest(
            reference=str(debit_id),
            amount_paise=mandate.amount_paise,
            description=f"{gym_name} membership renewal",
            customer=_customer(member),
            provider_customer_id=mandate.provider_customer_id,
            provider_token_id=mandate.provider_token_id,
            notes={"gym_id": str(gym_id), "member_id": str(member.id), "debit_id": str(debit_id)},
        )
    try:
        order_id = get_gateway().request_debit(request)
    except GatewayError as exc:
        log.warning("AutoPay debit refused by the gateway: %s", exc)
        _debit_failed(gym_id, debit_id, "The gateway refused the debit")
        return "failed"
    with scoped_session(gym_id=gym_id) as session:
        # Only from requesting: the result may already have arrived by webhook.
        session.execute(
            update(MandateDebit)
            .where(MandateDebit.id == debit_id, MandateDebit.status == "requesting")
            .values(status="requested", provider_order_id=order_id)
        )
        session.execute(
            update(MandateDebit)
            .where(MandateDebit.id == debit_id, MandateDebit.provider_order_id.is_(None))
            .values(provider_order_id=order_id)
        )
    return "requested"


def _debit_failed(gym_id: UUID, debit_id: UUID, reason: str) -> None:
    """Part A: a failed debit is normal. The member gets a payment link and the usual
    reminders, which leave out only members whose AutoPay is still expected to pay."""
    with scoped_session(gym_id=gym_id) as session:
        debit = session.get(MandateDebit, debit_id, with_for_update=True)
        if debit is None or debit.status in ("paid", "failed"):
            return
        debit.status = "failed"
        debit.failure_reason = reason
        debit.settled_at = clock.now()
        if not features_for(gym_id)["online_payments"]:
            return  # The reminders still carry the fees page link.
        try:
            link = payment_link_for(session, gym_id, debit.member_id, created_by=None)
        except AppError as exc:
            log.info("no payment link after a failed debit: %s", exc.code)
            return
        _queue_link_message(session, gym_id, link, "autopay_failed")


# --- Gateway webhooks (B11) ----------------------------------------------------------


def process_gateway_event_job(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    """Worker job. Every step is safe to repeat: a payment is recorded once by its
    gateway id, and statuses only move forward (NFR-5)."""
    raw = decrypt(payload["body"])
    if raw is None:
        raise ValueError("saved gateway event could not be decrypted")
    event = gateway_events.parse_event(json.loads(raw))
    if isinstance(event, gateway_events.LinkPaid):
        _on_link_paid(event.provider_link_id, event.payment)
    elif isinstance(event, gateway_events.LinkClosed):
        _on_link_closed(event.provider_link_id, event.status)
    elif isinstance(event, gateway_events.PaymentSettled):
        _on_payment(event.payment)
    elif isinstance(event, gateway_events.TokenChanged):
        _on_token(event.provider_token_id, event.status)


def _find(model: Any, column: Any, value: str | None) -> tuple[UUID, UUID] | None:
    """The gym and id of the row a gateway reference names. Worker scope: the event
    names no gym, and the work then happens in the row's own gym."""
    if not value:
        return None
    with scoped_session(scope="worker") as session:
        row = session.execute(select(model.gym_id, model.id).where(column == value)).first()
    return (row[0], row[1]) if row else None


def _record(session: Session, gym_id: UUID, member_id: UUID, payment: GatewayPayment, source: str) -> Payment:
    """Record gateway money as a payment from the time it was paid: a late confirmation
    still renews from the payment date (Part A edge cases)."""
    paid_on = clock.local_date(payment.paid_at, members.gym_facts(session, gym_id).timezone)
    request = billing.PaymentRequest(
        member_id=member_id,
        amount_paise=payment.amount_paise,
        method="online",
        paid_on=paid_on,
        # The gateway's payment id: the same payment can never be recorded twice.
        idempotency_key=f"gateway:{payment.id}",
        reference=payment.id,
        # A balance left after a gateway payment is owed at once; reminders follow it.
        balance_due_on=paid_on,
        note=source,
    )
    suggested_now = members.suggest_renewal_start(session, gym_id, member_id)
    suggested_then = members.suggest_renewal_start(session, gym_id, member_id, paid_on=paid_on)
    if suggested_then != suggested_now:
        request = replace(request, starts_on=suggested_then, start_reason=f"Paid online on {paid_on.isoformat()}")
    actor = billing.Actor(user_id=None, name=source, is_owner=False)
    return billing.record_payment(session, gym_id=gym_id, actor=actor, request=request, is_online=True)


def _on_link_paid(provider_link_id: str, payment: GatewayPayment) -> None:
    found = _find(PaymentLink, PaymentLink.provider_link_id, provider_link_id)
    if found is None:
        alert(f"gateway-unmatched:{payment.id}", f"gateway payment {payment.id} is for a link not in our records")
        return
    gym_id, link_id = found
    with scoped_session(gym_id=gym_id) as session:
        link = session.get(PaymentLink, link_id, with_for_update=True)
        assert link is not None
        recorded = _record(session, gym_id, link.member_id, payment, "Payment link")
        link.status = "paid"
        link.payment_id = link.payment_id or recorded.id


def _on_link_closed(provider_link_id: str, status: str) -> None:
    found = _find(PaymentLink, PaymentLink.provider_link_id, provider_link_id)
    if found is None:
        return
    with scoped_session(gym_id=found[0]) as session:
        session.execute(
            update(PaymentLink).where(PaymentLink.id == found[1], PaymentLink.status == "created").values(status=status)
        )


def _on_payment(payment: GatewayPayment) -> None:
    """An AutoPay debit or approval. Link payments come as payment_link.paid instead."""
    debit = _find(MandateDebit, MandateDebit.id, payment.notes.get("debit_id")) or _find(
        MandateDebit, MandateDebit.provider_order_id, payment.order_id
    )
    if debit is not None:
        if payment.status == "captured":
            _debit_paid(debit[0], debit[1], payment)
        elif payment.status == "failed":
            _debit_failed(debit[0], debit[1], payment.error or "The debit failed")
        return
    mandate = _find(Mandate, Mandate.provider_order_id, payment.order_id)
    if mandate is None:
        return
    if payment.status in ("authorized", "captured"):
        _mandate_approved(mandate[0], mandate[1], payment)
    elif payment.status == "failed":
        _on_mandate_status(mandate[0], mandate[1], "rejected")


def _debit_paid(gym_id: UUID, debit_id: UUID, payment: GatewayPayment) -> None:
    with scoped_session(gym_id=gym_id) as session:
        debit = session.get(MandateDebit, debit_id, with_for_update=True)
        assert debit is not None
        # Recorded even after a failure was reported: the money arrived. If the member
        # paid by link meanwhile, record_payment flags it for the owner to refund.
        recorded = _record(session, gym_id, debit.member_id, payment, "UPI AutoPay")
        debit.status = "paid"
        debit.payment_id = debit.payment_id or recorded.id
        debit.provider_order_id = debit.provider_order_id or payment.order_id
        debit.settled_at = debit.settled_at or clock.now()


def _mandate_approved(gym_id: UUID, mandate_id: UUID, payment: GatewayPayment) -> None:
    with scoped_session(gym_id=gym_id) as session:
        mandate = session.get(Mandate, mandate_id, with_for_update=True)
        assert mandate is not None
        mandate.provider_token_id = mandate.provider_token_id or payment.token_id
        mandate.provider_customer_id = mandate.provider_customer_id or payment.customer_id
        if mandate.status == "pending":
            mandate.status = "active"
            mandate.activated_at = clock.now()
        elif mandate.status not in OPEN_MANDATE and mandate.provider_token_id:
            # Approved after the member turned it off or replaced it: stop it again.
            _end_mandate(session, mandate, mandate.status, mandate.end_reason or "member")


def _on_token(provider_token_id: str, status: str) -> None:
    found = _find(Mandate, Mandate.provider_token_id, provider_token_id)
    if found is None:
        # Not linked yet: the approval payment's event links the token and activates.
        log.info("token event before its approval payment; nothing to do")
        return
    _on_mandate_status(found[0], found[1], status)


def _on_mandate_status(gym_id: UUID, mandate_id: UUID, status: str) -> None:
    moves = {
        "active": ("pending", "paused"),
        "paused": ("active",),
        "cancelled": OPEN_MANDATE,
        "rejected": OPEN_MANDATE,
    }
    with scoped_session(gym_id=gym_id) as session:
        mandate = session.get(Mandate, mandate_id, with_for_update=True)
        assert mandate is not None
        if mandate.status not in moves[status]:
            return
        mandate.status = status
        if status == "active":
            mandate.activated_at = mandate.activated_at or clock.now()
        elif status in ("cancelled", "rejected"):
            # Ended at the gateway (in the member's UPI app): nothing to cancel there.
            mandate.ended_at = clock.now()
            mandate.end_reason = "gateway"


# --- The daily comparison (NFR-5) -----------------------------------------------------


def gateway_gym_ids() -> list[UUID]:
    """Gyms that take online payments or AutoPay."""
    with scoped_session() as session:
        # platform_gyms() is SECURITY DEFINER: the worker may list gyms without a gym scope.
        ids = [UUID(str(r)) for r in session.execute(text("SELECT id FROM platform_gyms()")).scalars()]
    return [g for g in ids if features_for(g)["online_payments"] or features_for(g)["autopay"]]


def compare_with_gateway(gym_id: UUID) -> dict[str, int]:
    """Recover payments and AutoPay approvals whose webhook never came, give up debits
    never sent, expire old approvals, and alert on gateway payments missing from our
    records. Safe to repeat."""
    gateway, now = get_gateway(), clock.now()
    with scoped_session(gym_id=gym_id) as session:
        pending_orders = session.scalars(
            select(Mandate.provider_order_id).where(
                Mandate.gym_id == gym_id, Mandate.status == "pending", Mandate.provider_order_id.is_not(None)
            )
        ).all()
    # Approvals first, so one approved in time but reported late is not expired below.
    for order_id in pending_orders:
        for payment in gateway.order_payments(str(order_id)):
            _on_payment(payment)
    with scoped_session(gym_id=gym_id) as session:
        session.execute(
            update(Mandate)
            .where(Mandate.gym_id == gym_id, Mandate.status == "pending", Mandate.approval_expires_at < now)
            .values(status="expired", ended_at=now, end_reason="not_approved")
        )
        open_links = (
            session.execute(
                select(PaymentLink.provider_link_id).where(
                    PaymentLink.gym_id == gym_id, PaymentLink.status == "created"
                )
            )
            .scalars()
            .all()
        )
        waiting = session.execute(
            select(MandateDebit.id, MandateDebit.provider_order_id, MandateDebit.created_at).where(
                MandateDebit.gym_id == gym_id, MandateDebit.status.in_(("requesting", "requested"))
            )
        ).all()
    for provider_link_id in open_links:
        state = gateway.link_state(provider_link_id)
        for payment in state.payments:
            if payment.status == "captured":
                _on_link_paid(provider_link_id, payment)
        if state.status in ("expired", "cancelled"):
            _on_link_closed(provider_link_id, state.status)
    for debit_id, order_id, created_at in waiting:
        if order_id is None:
            if created_at < now - UNSENT_DEBIT_AGE:
                _debit_failed(gym_id, debit_id, "No answer from the gateway")
            continue
        for payment in gateway.order_payments(order_id):
            _on_payment(payment)
    return _unknown_payments(gym_id, gateway.payments_between(str(gym_id), now - timedelta(days=COMPARISON_DAYS), now))


def _unknown_payments(gym_id: UUID, found: list[GatewayPayment]) -> dict[str, int]:
    captured = [p for p in found if p.status == "captured"]
    with scoped_session(gym_id=gym_id) as session:
        known = set(
            session.scalars(
                select(Payment.reference).where(
                    Payment.gym_id == gym_id, Payment.reference.in_([p.id for p in captured])
                )
            )
        )
        approvals = set(
            session.scalars(
                select(Mandate.provider_order_id).where(
                    Mandate.gym_id == gym_id,
                    Mandate.provider_order_id.in_([p.order_id for p in captured if p.order_id]),
                )
            )
        )
    unknown = [p for p in captured if p.id not in known and p.order_id not in approvals]
    if unknown:
        alert(
            f"gateway-unknown:{gym_id}",
            f"{len(unknown)} gateway payments for gym {gym_id} are not in our records; first {unknown[0].id}",
        )
    log.info("gateway comparison gym=%s captured=%d matched=%d", gym_id, len(captured), len(captured) - len(unknown))
    return {"captured": len(captured), "unknown": len(unknown)}
