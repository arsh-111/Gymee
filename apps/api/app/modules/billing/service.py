"""Gym fee payments, voids, refunds and receipts (PAY-1 to PAY-5, PAY-8, PAY-9).

A payment, its membership change, its receipt number, the audit entry and the job that
sends the receipt are saved in one transaction (B3), so a crash never loses a receipt.
Other modules import only this file from billing.
"""

import hashlib
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.crypto import encrypt
from app.core.db import scoped_session
from app.core.errors import AppError, conflict, not_found
from app.core.ids import new_id
from app.core.money import format_rupees
from app.core.outbox import enqueue
from app.core.settings import get_settings
from app.integrations.messaging.base import OutgoingMessage
from app.integrations.payments import events as gateway_events
from app.integrations.payments import webhook_secret
from app.integrations.storage import get_storage
from app.modules.audit import service as audit
from app.modules.billing import documents, rules
from app.modules.billing.models import Invoice, InvoiceFile, Mandate, MandateDebit, Payment, PaymentAdjustment
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.members import service as members
from app.modules.messages import service as messages
from app.modules.plans import service as plans

METHODS = ("cash", "upi", "card", "bank_transfer")


@dataclass(frozen=True)
class PaymentRequest:
    member_id: UUID
    amount_paise: int
    method: str
    paid_on: date
    idempotency_key: str
    reference: str | None = None
    plan_id: UUID | None = None
    starts_on: date | None = None
    start_reason: str | None = None
    activate: bool = True
    balance_due_on: date | None = None
    note: str | None = None


@dataclass(frozen=True)
class Actor:
    # None for the system: a payment confirmed by the gateway (PAY-6, PAY-7).
    user_id: UUID | None
    name: str
    is_owner: bool


# --- Reading --------------------------------------------------------------------


def _adjustments(session: Session, payment_ids: list[UUID]) -> dict[UUID, list[PaymentAdjustment]]:
    result: dict[UUID, list[PaymentAdjustment]] = {}
    if not payment_ids:
        return result
    for row in session.scalars(select(PaymentAdjustment).where(PaymentAdjustment.payment_id.in_(payment_ids))):
        result.setdefault(row.payment_id, []).append(row)
    return result


def _invoices(session: Session, payment_ids: list[UUID]) -> dict[UUID, Invoice]:
    if not payment_ids:
        return {}
    return {i.payment_id: i for i in session.scalars(select(Invoice).where(Invoice.payment_id.in_(payment_ids)))}


def describe(
    payment: Payment, adjustments: list[PaymentAdjustment], invoice: Invoice | None, member_name: str = ""
) -> dict[str, Any]:
    is_voided = any(a.kind == "void" for a in adjustments)
    refunded = sum(a.amount_paise for a in adjustments if a.kind == "refund")
    return {
        "id": payment.id,
        "member_id": payment.member_id,
        "member_name": member_name,
        "amount_paise": payment.amount_paise,
        "method": payment.method,
        "paid_on": payment.paid_on,
        "reference": payment.reference,
        "is_flagged": payment.is_flagged,
        "flag_reason": payment.flag_reason,
        "recorded_by_name": payment.recorded_by_name,
        "created_at": payment.created_at,
        "status": "voided" if is_voided else ("refunded" if refunded else "confirmed"),
        "refunded_paise": refunded,
        "receipt_number": invoice.number_text if invoice else None,
        "invoice_id": invoice.id if invoice else None,
        "adjustments": [
            {
                "kind": a.kind,
                "amount_paise": a.amount_paise,
                "reason": a.reason,
                "recorded_by_name": a.recorded_by_name,
                "created_at": a.created_at,
            }
            for a in adjustments
        ],
    }


def _describe_many(session: Session, payments: list[Payment], names: dict[UUID, str]) -> list[dict[str, Any]]:
    ids = [p.id for p in payments]
    adjustments, invoices = _adjustments(session, ids), _invoices(session, ids)
    return [describe(p, adjustments.get(p.id, []), invoices.get(p.id), names.get(p.member_id, "")) for p in payments]


def get_payment(session: Session, gym_id: UUID, payment_id: UUID) -> Payment:
    payment = session.get(Payment, payment_id)
    if payment is None or payment.gym_id != gym_id:
        raise not_found("payment")
    return payment


def payment_detail(session: Session, gym_id: UUID, payment_id: UUID) -> dict[str, Any]:
    payment = get_payment(session, gym_id, payment_id)
    member = members.get_member(session, gym_id, payment.member_id)
    return _describe_many(session, [payment], {member.id: member.name})[0]


def member_payments(session: Session, gym_id: UUID, member_id: UUID) -> list[dict[str, Any]]:
    member = members.get_member(session, gym_id, member_id)
    rows = list(
        session.scalars(
            select(Payment)
            .where(Payment.gym_id == gym_id, Payment.member_id == member_id)
            .order_by(Payment.created_at.desc())
        )
    )
    return _describe_many(session, rows, {member.id: member.name})


@identity.privacy.exports("payments")
def _export_payments(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    """USR-15: every gym fee paid and every AutoPay approval, gym by gym."""
    kept = ("paid_on", "amount_paise", "method", "reference", "receipt_number", "status", "refunded_paise")
    records = []
    for member in members.own_records(session, user_id):
        payments = member_payments(session, member.gym_id, member.id)
        mandates = session.scalars(
            select(Mandate).where(Mandate.member_id == member.id).order_by(Mandate.created_at)
        ).all()
        records.append(
            {
                "gym": gyms.get_gym(session, member.gym_id).name,
                "fees": [{k: p[k] for k in kept} for p in payments],
                "autopay": [
                    {
                        "amount_paise": m.amount_paise,
                        "status": m.status,
                        "started_at": m.activated_at,
                        "ended_at": m.ended_at,
                    }
                    for m in mandates
                ],
            }
        )
    return records


def list_payments(session: Session, gym_id: UUID, *, from_on: date, to_on: date) -> dict[str, Any]:
    """Payments in a date range, newest first, with totals that leave out voids and refunds."""
    if to_on < from_on:
        raise AppError("invalid_range", "The end date is before the start date.", 422, "to")
    if (to_on - from_on).days > 366:
        raise AppError("invalid_range", "Choose at most one year.", 422, "to")
    rows = list(
        session.scalars(
            select(Payment)
            .where(Payment.gym_id == gym_id, Payment.paid_on >= from_on, Payment.paid_on <= to_on)
            .order_by(Payment.paid_on.desc(), Payment.created_at.desc())
        )
    )
    names = members.member_names(session, gym_id, list({p.member_id for p in rows}))
    items = _describe_many(session, rows, names)
    collected = sum(i["amount_paise"] - i["refunded_paise"] for i in items if i["status"] != "voided")
    return {"items": items, "collected_paise": collected, "count": sum(1 for i in items if i["status"] != "voided")}


def payments_for_reports(session: Session, gym_id: UUID, *, from_on: date, to_on: date) -> list[dict[str, Any]]:
    """What reports add up for each payment in a range, in one query: member, amount,
    refunds, status (as describe() works it out), method and day. Unlike list_payments it
    loads no receipts or names, which the dashboard and analytics never show."""
    adjustments = (
        select(
            PaymentAdjustment.payment_id,
            func.coalesce(func.sum(PaymentAdjustment.amount_paise).filter(PaymentAdjustment.kind == "refund"), 0).label(
                "refunded_paise"
            ),
            func.bool_or(PaymentAdjustment.kind == "void").label("is_voided"),
        )
        .where(PaymentAdjustment.gym_id == gym_id)
        .group_by(PaymentAdjustment.payment_id)
        .subquery()
    )
    rows = session.execute(
        select(
            Payment.member_id,
            Payment.amount_paise,
            Payment.method,
            Payment.paid_on,
            adjustments.c.refunded_paise,
            adjustments.c.is_voided,
        )
        .outerjoin(adjustments, adjustments.c.payment_id == Payment.id)
        .where(Payment.gym_id == gym_id, Payment.paid_on >= from_on, Payment.paid_on <= to_on)
    )
    return [
        {
            "member_id": member_id,
            "amount_paise": amount_paise,
            "method": method,
            "paid_on": paid_on,
            "refunded_paise": int(refunded or 0),
            "status": "voided" if is_voided else ("refunded" if refunded else "confirmed"),
        }
        for member_id, amount_paise, method, paid_on, refunded, is_voided in rows
    ]


def _paid_on_period(session: Session, period_id: UUID, *, excluding: UUID | None = None) -> int:
    """What has been paid towards a period: payments that are not voided."""
    voided = select(PaymentAdjustment.payment_id).where(PaymentAdjustment.kind == "void")
    statement = select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
        Payment.membership_id == period_id, Payment.id.not_in(voided)
    )
    if excluding is not None:
        statement = statement.where(Payment.id != excluding)
    return int(session.execute(statement).scalar_one())


# --- What the next payment is for -------------------------------------------------


def payment_quote(session: Session, gym_id: UUID, member_id: UUID, plan_id: UUID | None) -> dict[str, Any]:
    """What staff see before taking money: the first payment, the balance, or a renewal
    with its suggested dates (B1). Staff may change the start date with a reason."""
    members.get_member(session, gym_id, member_id)
    period = members.current_period_view(session, member_id)
    today = members.gym_facts(session, gym_id).today
    kind = rules.next_payment_kind(
        has_period=period is not None,
        is_activated=bool(period and period.is_activated),
        balance_paise=period.balance_paise if period else 0,
        starts_on=period.starts_on if period else None,
        today=today,
    )
    if period and kind == "first_payment":
        owed = period.price_paise - _paid_on_period(session, period.id)
        return _quote(kind, period, owed, period.starts_on, period.ends_on)
    if period and kind == "balance":
        return _quote(kind, period, period.balance_paise, period.starts_on, period.ends_on)
    if period and kind == "already_renewed":
        return _quote(kind, period, 0, period.starts_on, period.ends_on)
    chosen = plan_id or (period.plan_id if period else None)
    if chosen is None:
        raise AppError("plan_required", "Choose a plan.", 422, "plan_id")
    plan = plans.choosable_plan(session, gym_id, chosen)
    starts_on = members.suggest_renewal_start(session, gym_id, member_id)
    return {
        "kind": "renewal",
        "plan_id": plan.id,
        "plan_name": plan.name,
        "amount_paise": plan.price_paise or 0,
        "suggested_starts_on": starts_on,
        "ends_on": members.period_end(starts_on, plan.length_months),
    }


def payment_quote_or_none(session: Session, gym_id: UUID, member_id: UUID) -> dict[str, Any] | None:
    """payment_quote on the member's own plan, or None when there is no plan with a fee."""
    try:
        return payment_quote(session, gym_id, member_id, None)
    except AppError:
        return None


def renewal_fee(session: Session, gym_id: UUID, member_id: UUID) -> int | None:
    """Today's fee for the member's current plan: what AutoPay would take (PAY-7)."""
    period = members.current_period_view(session, member_id)
    if period is None:
        return None
    try:
        return plans.choosable_plan(session, gym_id, period.plan_id).price_paise
    except AppError:
        return None


def autopay_due_date(session: Session, gym_id: UUID, mandate: Mandate, timezone: str) -> date | None:
    """The due date this active mandate will pay, or None. AutoPay pays a renewal at the
    approved fee that falls due after it was turned on; never a first payment or balance,
    a renewal already paid, or a new fee the member has not approved (Part A)."""
    quote = payment_quote_or_none(session, gym_id, mandate.member_id)
    period = members.current_period_view(session, mandate.member_id)
    if quote is None or period is None or quote["kind"] != "renewal" or quote["amount_paise"] != mandate.amount_paise:
        return None
    activated_on = clock.local_date(mandate.activated_at or mandate.created_at, timezone)
    return period.ends_on if period.ends_on >= activated_on else None


def covered_by_autopay(session: Session, gym_id: UUID) -> set[UUID]:
    """Members whose next renewal AutoPay is expected to pay. Reminders leave them out
    until a debit fails (Part A: a failed debit moves the member to the usual reminders)."""
    timezone = members.gym_facts(session, gym_id).timezone
    covered = set()
    for mandate in session.scalars(select(Mandate).where(Mandate.gym_id == gym_id, Mandate.status == "active")):
        due_on = autopay_due_date(session, gym_id, mandate, timezone)
        if due_on is None:
            continue
        failed = session.scalars(
            select(MandateDebit.id).where(
                MandateDebit.mandate_id == mandate.id, MandateDebit.due_on == due_on, MandateDebit.status == "failed"
            )
        ).first()
        if failed is None:
            covered.add(mandate.member_id)
    return covered


def amounts_owed(session: Session, gym_id: UUID, people: list[members.MemberSnapshot]) -> dict[UUID, int]:
    """What each member owes next, as payment_quote works it out, in two queries however
    many members: the first payment, a balance, or the renewal at today's fee (0 when the
    plan no longer has a fee to renew on, or nothing is owed yet)."""
    today = members.gym_facts(session, gym_id).today
    fees = {p.id: p.price_paise or 0 for p in plans.list_plans(session, gym_id, include_unpriced=False)}
    unpaid = [s.period_id for s in people if s.period_id is not None and not s.is_activated]
    voided = select(PaymentAdjustment.payment_id).where(PaymentAdjustment.kind == "void")
    rows = session.execute(
        select(Payment.membership_id, func.sum(Payment.amount_paise))
        .where(Payment.membership_id.in_(unpaid), Payment.id.not_in(voided))
        .group_by(Payment.membership_id)
    )
    paid = {membership_id: int(total) for membership_id, total in rows}
    owed = {}
    for person in people:
        kind = rules.next_payment_kind(
            has_period=person.period_id is not None,
            is_activated=person.is_activated,
            balance_paise=person.balance_paise,
            starts_on=person.starts_on,
            today=today,
        )
        if kind == "first_payment":
            owed[person.id] = max(person.price_paise - paid.get(person.period_id, 0), 0)
        elif kind == "balance":
            owed[person.id] = person.balance_paise
        elif kind == "renewal" and person.plan_id is not None:
            owed[person.id] = fees.get(person.plan_id, 0)
        else:
            owed[person.id] = 0
    return owed


def _quote(kind: str, period: members.PeriodView, owed: int, starts_on: date, ends_on: date) -> dict[str, Any]:
    return {
        "kind": kind,
        "plan_id": period.plan_id,
        "plan_name": "",
        "amount_paise": max(owed, 0),
        "suggested_starts_on": starts_on,
        "ends_on": ends_on,
    }


# --- Recording ------------------------------------------------------------------


def _check_request(session: Session, gym_id: UUID, request: PaymentRequest, today: date, *, is_online: bool) -> None:
    # "online" is the gateway's alone: staff record what they took in hand.
    if request.method not in (("online",) if is_online else METHODS):
        raise AppError("invalid_method", "Choose cash, UPI, card or bank transfer.", 422, "method")
    if request.amount_paise <= 0:
        raise AppError("invalid_amount", "Enter an amount above zero.", 422, "amount_paise")
    if request.paid_on > today:
        raise AppError("invalid_paid_on", "The payment date cannot be in the future.", 422, "paid_on")
    if request.reference:
        taken = session.scalars(
            select(Payment.id).where(Payment.gym_id == gym_id, Payment.reference == request.reference)
        ).first()
        if taken:
            raise conflict(
                "duplicate_reference", "A payment with this reference is already recorded.", {"payment_id": str(taken)}
            )


def _target_period(
    session: Session, gym_id: UUID, request: PaymentRequest, today: date
) -> tuple[members.PeriodView | None, str | None]:
    """Which period this money pays for, or a reason to flag it (edge case "pays twice")."""
    period = members.current_period_view(session, request.member_id)
    if period and (not period.is_activated or period.balance_paise > 0):
        return period, None
    if period and period.starts_on > today:
        return None, "already_renewed"
    plan_id = request.plan_id or (period.plan_id if period else None)
    if plan_id is None:
        raise AppError("plan_required", "Choose a plan.", 422, "plan_id")
    suggested = members.suggest_renewal_start(session, gym_id, request.member_id)
    starts_on = request.starts_on or suggested
    if starts_on != suggested and not (request.start_reason and request.start_reason.strip()):
        raise AppError(
            "start_reason_required", "Say why the start date differs from the suggested one.", 422, "start_reason"
        )
    reason = request.start_reason if starts_on != suggested else None
    return members.start_renewal(
        session, gym_id=gym_id, member_id=request.member_id, plan_id=plan_id, starts_on=starts_on, reason=reason
    ), None


def record_payment(
    session: Session, *, gym_id: UUID, actor: Actor, request: PaymentRequest, is_online: bool = False
) -> Payment:
    """PAY-1 to PAY-4, and money the gateway confirmed (is_online, PAY-6 and PAY-7).
    Repeating a call with the same idempotency key returns the first payment and changes
    nothing (rule 4). Raises 409 for a reused reference or a removed member, 422 for
    invalid input or a part payment without a due date."""
    existing = session.scalars(
        select(Payment).where(Payment.gym_id == gym_id, Payment.idempotency_key == request.idempotency_key)
    ).first()
    if existing is not None:
        return existing
    member = members.lock_member(session, gym_id, request.member_id)
    if member.is_removed:
        raise conflict("member_removed", "Restore this member before taking a payment.")
    today = members.gym_facts(session, gym_id).today
    _check_request(session, gym_id, request, today, is_online=is_online)
    period, flag = _target_period(session, gym_id, request, today)
    allocation = None
    if period is not None:
        allocation = rules.allocate(
            price_paise=period.price_paise,
            paid_before_paise=_paid_on_period(session, period.id),
            amount_paise=request.amount_paise,
        )
        if allocation.balance_paise > 0 and request.balance_due_on is None:
            raise AppError("balance_due_required", "Choose when the balance is due.", 422, "balance_due_on")
        if allocation.overpaid_paise > 0:
            flag = "overpaid"
    # The row is written once, complete: the database refuses any later change (rule 3).
    payment = Payment(
        id=new_id(),
        gym_id=gym_id,
        member_id=member.id,
        membership_id=period.id if period else None,
        amount_paise=request.amount_paise,
        method=request.method,
        paid_on=request.paid_on,
        reference=(request.reference or None),
        idempotency_key=request.idempotency_key,
        is_flagged=bool(flag),
        flag_reason=flag,
        recorded_by=actor.user_id,
        recorded_by_name=actor.name,
        note=request.note,
        created_at=clock.now(),
    )
    session.add(payment)
    session.flush()
    if period is not None and allocation is not None:
        # B9: activating on a part payment is the owner's choice; it defaults to yes.
        activate = request.activate or not actor.is_owner or allocation.balance_paise == 0
        members.set_period_payment_state(
            session,
            gym_id=gym_id,
            period_id=period.id,
            balance_paise=allocation.balance_paise,
            balance_due_on=request.balance_due_on,
            is_activated=period.is_activated or activate,
        )
    invoice = _create_invoice(session, gym_id, payment, member.name, member.mobile)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor.user_id,
        action="payment.recorded",
        entity="payment",
        entity_id=payment.id,
        after={"member_id": member.id, "amount_paise": payment.amount_paise, "method": payment.method, "flag": flag},
    )
    enqueue(
        session,
        "billing.send_receipt",
        {"invoice_id": str(invoice.id)},
        gym_id=gym_id,
        dedupe_key=f"receipt:{invoice.id}",
    )
    return payment


# --- Receipts and invoices (PAY-4, PAY-5) -----------------------------------------


def _next_receipt_number(session: Session, gym_id: UUID) -> int:
    # The upsert locks this gym's counter row until the transaction ends, so numbers run
    # in order with no gaps from rolled-back payments and no duplicates (data model).
    return int(
        session.execute(
            text(
                "INSERT INTO receipt_counters (gym_id, last_number) VALUES (:g, 1)"
                " ON CONFLICT (gym_id) DO UPDATE SET last_number = receipt_counters.last_number + 1"
                " RETURNING last_number"
            ),
            {"g": gym_id},
        ).scalar_one()
    )


def _create_invoice(session: Session, gym_id: UUID, payment: Payment, member_name: str, mobile: str) -> Invoice:
    """A receipt, or a tax invoice when the gym has a GST number (PAY-5). The seller's
    details are copied in, so later settings changes never alter an issued receipt."""
    gym = gyms.read_gym_settings(session, gym_id)
    is_tax = bool(gym["gst_number"])
    description = "Gym membership fee"
    if is_tax:
        taxable, cgst, sgst = rules.gst_split(payment.amount_paise, rate_percent=get_settings().GST_RATE_PERCENT)
        half = get_settings().GST_RATE_PERCENT / 2
        lines = [
            {"label": description, "amount_paise": taxable},
            {"label": f"CGST {half:g}%", "amount_paise": cgst},
            {"label": f"SGST {half:g}%", "amount_paise": sgst},
        ]
    else:
        lines = [{"label": description, "amount_paise": payment.amount_paise}]
    number = _next_receipt_number(session, gym_id)
    invoice = Invoice(
        id=new_id(),
        gym_id=gym_id,
        payment_id=payment.id,
        number=number,
        number_text=rules.receipt_number(gym["receipt_prefix"] or "R", number),
        is_tax_invoice=is_tax,
        seller={
            "name": gym["receipt_name"] or gym["name"],
            "address": gym["address"],
            "gst_number": gym["gst_number"],
            "contact_number": gym["contact_number"],
            "gym_name": gym["name"],
        },
        buyer={"name": member_name, "mobile": mobile},
        lines=lines,
        total_paise=payment.amount_paise,
        created_at=clock.now(),
    )
    session.add(invoice)
    session.flush()
    return invoice


def get_invoice(session: Session, gym_id: UUID, invoice_id: UUID) -> Invoice:
    invoice = session.get(Invoice, invoice_id)
    if invoice is None or invoice.gym_id != gym_id:
        raise not_found("invoice")
    return invoice


def invoice_for_member(session: Session, gym_id: UUID, invoice_id: UUID, user_id: UUID) -> Invoice:
    """A member may open only their own receipts."""
    invoice = get_invoice(session, gym_id, invoice_id)
    payment = get_payment(session, gym_id, invoice.payment_id)
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None or member.id != payment.member_id:
        raise not_found("invoice")
    return invoice


# --- Voids and refunds (PAY-8) ----------------------------------------------------


def _require_reason(reason: str) -> str:
    if not reason.strip():
        raise AppError("reason_required", "Give a reason.", 422, "reason")
    return reason.strip()


def void_payment(session: Session, *, gym_id: UUID, actor: Actor, payment_id: UUID, reason: str) -> Payment:
    """A payment recorded by mistake. Its money no longer counts towards the period: a
    renewal paid only by it is cancelled, and a first period goes back to Pending payment.
    The payment row stays (rule 3). Voiding twice changes nothing."""
    reason = _require_reason(reason)
    payment = get_payment(session, gym_id, payment_id)
    # Payments cannot be locked (the app may not update them), so changes to one member's
    # money are serialised on the member row instead.
    members.lock_member(session, gym_id, payment.member_id)
    adjustments = _adjustments(session, [payment.id]).get(payment.id, [])
    if any(a.kind == "void" for a in adjustments):
        return payment
    if any(a.kind == "refund" for a in adjustments):
        raise conflict("already_refunded", "A refunded payment cannot be voided.")
    session.add(
        PaymentAdjustment(
            id=new_id(),
            gym_id=gym_id,
            payment_id=payment.id,
            kind="void",
            amount_paise=payment.amount_paise,
            reason=reason,
            recorded_by=actor.user_id,
            recorded_by_name=actor.name,
            created_at=clock.now(),
        )
    )
    session.flush()
    if payment.membership_id is not None:
        _rebalance_after_void(session, gym_id, payment)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor.user_id,
        action="payment.voided",
        entity="payment",
        entity_id=payment.id,
        reason=reason,
    )
    return payment


def _rebalance_after_void(session: Session, gym_id: UUID, payment: Payment) -> None:
    assert payment.membership_id is not None
    period = next((p for p in members.period_views(session, payment.member_id) if p.id == payment.membership_id), None)
    if period is None:
        return
    still_paid = _paid_on_period(session, period.id)
    if still_paid == 0 and period.source == "renewal":
        members.cancel_period(session, gym_id=gym_id, period_id=period.id)
        return
    balance = max(period.price_paise - still_paid, 0)
    # Imported periods were paid at the counter before the app, so they stay paid.
    is_activated = still_paid > 0 or period.source == "import"
    due = members.gym_facts(session, gym_id).today if balance > 0 else None
    members.set_period_payment_state(
        session,
        gym_id=gym_id,
        period_id=period.id,
        balance_paise=balance,
        balance_due_on=due,
        is_activated=is_activated,
    )


def refund_payment(
    session: Session, *, gym_id: UUID, actor: Actor, payment_id: UUID, amount_paise: int, method: str, reason: str
) -> Payment:
    """Money given back, in full or in part. Dates are not changed: the owner freezes or
    marks the member as left separately if needed."""
    reason = _require_reason(reason)
    payment = get_payment(session, gym_id, payment_id)
    # Payments cannot be locked (the app may not update them), so changes to one member's
    # money are serialised on the member row instead.
    members.lock_member(session, gym_id, payment.member_id)
    adjustments = _adjustments(session, [payment.id]).get(payment.id, [])
    if any(a.kind == "void" for a in adjustments):
        raise conflict("already_voided", "A voided payment cannot be refunded.")
    refunded = sum(a.amount_paise for a in adjustments if a.kind == "refund")
    if amount_paise <= 0 or amount_paise > payment.amount_paise - refunded:
        raise AppError("invalid_amount", "Refund at most what is left of this payment.", 422, "amount_paise")
    if method not in METHODS:
        raise AppError("invalid_method", "Choose cash, UPI, card or bank transfer.", 422, "method")
    session.add(
        PaymentAdjustment(
            id=new_id(),
            gym_id=gym_id,
            payment_id=payment.id,
            kind="refund",
            amount_paise=amount_paise,
            method=method,
            reason=reason,
            recorded_by=actor.user_id,
            recorded_by_name=actor.name,
            created_at=clock.now(),
        )
    )
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor.user_id,
        action="payment.refunded",
        entity="payment",
        entity_id=payment.id,
        after={"amount_paise": amount_paise, "method": method},
        reason=reason,
    )
    return payment


# --- Worker: the receipt PDF and WhatsApp message --------------------------------


def send_receipt_job(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    """Make the PDF once, then send it on WhatsApp (PAY-4). A retry reuses the PDF."""
    assert gym_id is not None
    settings = get_settings()
    with scoped_session(gym_id=gym_id) as session:
        invoice = get_invoice(session, gym_id, UUID(payload["invoice_id"]))
        payment = get_payment(session, gym_id, invoice.payment_id)
        stored = session.get(InvoiceFile, invoice.id)
        storage = get_storage()
        if stored is None:
            key = f"gyms/{gym_id}/receipts/{invoice.id}.pdf"
            storage.put(
                key,
                documents.receipt_pdf(
                    number=invoice.number_text,
                    is_tax_invoice=invoice.is_tax_invoice,
                    issued_on=payment.paid_on,
                    seller=invoice.seller,
                    buyer=invoice.buyer,
                    lines=invoice.lines,
                    total_paise=invoice.total_paise,
                    method=payment.method,
                    reference=payment.reference,
                ),
                "application/pdf",
            )
            session.add(InvoiceFile(invoice_id=invoice.id, gym_id=gym_id, storage_key=key, created_at=clock.now()))
        else:
            key = stored.storage_key
        link = settings.APP_BASE_URL.rstrip("/") + storage.link(key, settings.RECEIPT_LINK_DAYS * 86_400)
        delivery = messages.Delivery(
            member_id=payment.member_id,
            message=OutgoingMessage(
                invoice.buyer["mobile"],
                "receipt",
                {
                    "name": invoice.buyer["name"],
                    "amount": format_rupees(invoice.total_paise),
                    "gym_name": invoice.seller["gym_name"],
                    "number": invoice.number_text,
                    "link": link,
                },
                document_url=link,
            ),
            purpose="payment",
            dedupe_key=f"receipt:{invoice.id}",
        )
    # A retried job never sends a receipt twice; a failure raises so the job retries (rule 4).
    if messages.deliver(gym_id, delivery) == "failed":
        raise RuntimeError("receipt not sent")


def receipt_file(session: Session, gym_id: UUID, invoice: Invoice) -> bytes:
    """The PDF for staff or the member, made now if the worker has not made it yet."""
    stored = session.get(InvoiceFile, invoice.id)
    if stored is not None:
        data = get_storage().get(stored.storage_key)
        if data is not None:
            return data
    payment = get_payment(session, gym_id, invoice.payment_id)
    return documents.receipt_pdf(
        number=invoice.number_text,
        is_tax_invoice=invoice.is_tax_invoice,
        issued_on=payment.paid_on,
        seller=invoice.seller,
        buyer=invoice.buyer,
        lines=invoice.lines,
        total_paise=invoice.total_paise,
        method=payment.method,
        reference=payment.reference,
    )


def export_payments(session: Session, gym_id: UUID, *, from_on: date, to_on: date) -> bytes:
    """PAY-9: every payment in the range, voided ones included and marked."""
    listing = list_payments(session, gym_id, from_on=from_on, to_on=to_on)
    gym = gyms.read_gym_settings(session, gym_id)
    return documents.payments_workbook(listing["items"], gym_name=gym["name"], from_on=from_on, to_on=to_on)


# --- The member's own fees (APP-2) --------------------------------------------------


def _is_due(quote: dict[str, Any] | None, status: str) -> bool:
    """A renewal is shown once it is near (due soon) or late; a first payment or a
    balance whenever one is owed."""
    if not quote or quote["amount_paise"] <= 0:
        return False
    return quote["kind"] != "renewal" or status in ("due_soon", "expired", "inactive")


def amount_due_now(session: Session, gym_id: UUID, member_id: UUID) -> int:
    """What the member owes now, as their fees page shows it (APP-2), or 0: a payment link
    asks for this and nothing else (PAY-6)."""
    member = members.get_member(session, gym_id, member_id)
    quote = payment_quote_or_none(session, gym_id, member_id)
    status = members.status_of(session, member, members.gym_facts(session, gym_id))
    return int(quote["amount_paise"]) if quote is not None and _is_due(quote, status) else 0


def own_fees(session: Session, gym_id: UUID, user_id: UUID) -> dict[str, Any]:
    """APP-2: the member's plan, status, days left, what they owe next and their payments
    with receipts. Never internal notes, flags or who recorded a void."""
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None:
        raise not_found("member")
    detail = members.member_detail(session, gym_id, member.id)
    # None: no plan with a fee to renew on; the front desk sorts it out.
    quote = payment_quote_or_none(session, gym_id, member.id)
    payments = [
        {
            "id": p["id"],
            "amount_paise": p["amount_paise"],
            "refunded_paise": p["refunded_paise"],
            "method": p["method"],
            "paid_on": p["paid_on"],
            "status": p["status"],
            "receipt_number": p["receipt_number"],
            "invoice_id": p["invoice_id"],
        }
        for p in member_payments(session, gym_id, member.id)
    ]
    return {
        "status": detail["status"],
        "current_period": detail["current_period"],
        "next_payment": quote if _is_due(quote, detail["status"]) else None,
        "payments": payments,
    }


# --- Gateway webhooks (B11) ----------------------------------------------------------


def receive_webhook(body: bytes, signature: str, event_id: str | None) -> None:
    """Accept only a signed body, save it before anything else, and process it once,
    in a job keyed by the gateway's event id (B11, NFR-5). Raises 403 when unsigned."""
    if not gateway_events.is_signed(body, signature, webhook_secret()):
        raise AppError("forbidden", "Bad signature.", 403)
    key = event_id or hashlib.sha256(body).hexdigest()
    # Worker scope: a job with no gym can be de-duplicated only there (see outbox.py).
    with scoped_session(scope="worker") as session:
        enqueue(
            session,
            "billing.process_gateway_event",
            # Encrypted: the body holds the member's name and number.
            {"body": encrypt(body.decode())},
            gym_id=None,
            dedupe_key=f"gateway:{key}",
        )
