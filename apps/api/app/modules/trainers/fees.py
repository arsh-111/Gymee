"""Training fees (Release 2: TRN-2, TRN-4 to TRN-6, TRN-8, DSH-4).

Kept apart from gym fees (Part A "Gym fee and trainer fee"): their own table, receipts,
due dates, reminders and status. The server works out every amount and period from the
trainee's fee (rule 2); the trainer only says how many periods were paid and how.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.features import features_for
from app.core.ids import new_id
from app.core.money import format_rupees
from app.modules.audit import service as audit
from app.modules.identity import service as identity
from app.modules.members import service as members
from app.modules.messages import service as messages
from app.modules.trainers import profiles, rules
from app.modules.trainers.assignments import active_engagement
from app.modules.trainers.models import Engagement, Trainer, TrainerPayment, TrainerPaymentVoid


def require_fees(gym_id: UUID) -> None:
    if not features_for(gym_id)["trainer_fees"]:
        raise conflict("feature_off", "Training fees are not available at this gym.")


def receipt_number(receipt_no: int) -> str:
    return f"TR-{receipt_no:04d}"


# --- The owner (TRN-2) ------------------------------------------------------------------


def set_arrangement(
    session: Session,
    *,
    gym_id: UUID,
    actor_id: UUID,
    trainer_id: UUID,
    arrangement: str,
    fixed_monthly_paise: int | None,
    share_percent: int | None,
) -> Trainer:
    """TRN-2: what the gym pays this trainer. Fixed needs a monthly amount, share needs a
    percentage, both needs both; anything not used is cleared. Raises 404, 409
    feature_off and 422 missing_amount or missing_share."""
    trainer = profiles.get_trainer(session, gym_id, trainer_id, lock=True)
    require_fees(gym_id)
    uses_fixed, uses_share = arrangement in ("fixed", "both"), arrangement in ("share", "both")
    if uses_fixed and not fixed_monthly_paise:
        raise AppError("missing_amount", "Enter the monthly amount.", 422, "fixed_monthly_paise")
    if uses_share and not share_percent:
        raise AppError("missing_share", "Enter the trainer's share.", 422, "share_percent")
    before = {
        "arrangement": trainer.pay_arrangement,
        "fixed": trainer.fixed_monthly_paise,
        "share": trainer.share_percent,
    }
    trainer.pay_arrangement = arrangement
    trainer.fixed_monthly_paise = fixed_monthly_paise if uses_fixed else None
    trainer.share_percent = share_percent if uses_share else None
    trainer.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="trainer.pay_arrangement_changed",
        entity="trainer",
        entity_id=trainer.id,
        before=before,
        after={"arrangement": arrangement, "fixed": trainer.fixed_monthly_paise, "share": trainer.share_percent},
    )
    return trainer


# --- Each trainee's fee (TRN-4, TRN-6, TRN-8) -------------------------------------------


def _paid_until(session: Session, engagement_id: UUID) -> date | None:
    return session.scalar(
        select(func.max(TrainerPayment.period_ends_on))
        .outerjoin(TrainerPaymentVoid, TrainerPaymentVoid.payment_id == TrainerPayment.id)
        .where(TrainerPayment.engagement_id == engagement_id, TrainerPaymentVoid.payment_id.is_(None))
    )


def next_due_on(session: Session, engagement: Engagement) -> date | None:
    """TRN-8: the day after the last paid period, or the first due date; None without a fee."""
    if engagement.fee_paise is None:
        return None
    paid_until = _paid_until(session, engagement.id)
    return paid_until + timedelta(days=1) if paid_until else engagement.fee_starts_on


def _today(session: Session, gym_id: UUID) -> date:
    return clock.today_in(members.gym_facts(session, gym_id).timezone)


def fee_status(session: Session, gym_id: UUID, engagement: Engagement) -> str:
    facts = members.gym_facts(session, gym_id)
    return rules.fee_status(next_due_on(session, engagement), clock.today_in(facts.timezone), facts.due_soon_days)


def fee_view(session: Session, gym_id: UUID, engagement: Engagement, trainer: Trainer) -> dict[str, Any]:
    """One trainee's training fee: amount, period, next due date, status, payments, and
    the trainer's UPI link when the fee is paid to the trainer (TRN-5)."""
    receiver = rules.fee_receiver(trainer.pay_arrangement)
    has_qr = receiver == "trainer" and trainer.upi_id and engagement.fee_paise
    rows = session.execute(
        select(TrainerPayment, TrainerPaymentVoid)
        .outerjoin(TrainerPaymentVoid, TrainerPaymentVoid.payment_id == TrainerPayment.id)
        .where(TrainerPayment.engagement_id == engagement.id)
        .order_by(TrainerPayment.created_at.desc())
    ).all()
    return {
        "engagement_id": engagement.id,
        "trainer_name": trainer.name,
        "fee_paise": engagement.fee_paise,
        "fee_months": engagement.fee_months,
        "fee_starts_on": engagement.fee_starts_on,
        "next_due_on": next_due_on(session, engagement),
        "status": fee_status(session, gym_id, engagement),
        "receiver": receiver,
        "upi_link": (
            rules.upi_link(str(trainer.upi_id), trainer.name, int(engagement.fee_paise or 0), "Training fee")
            if has_qr
            else None
        ),
        "payments": [_describe_payment(p, v) for p, v in rows],
    }


def _describe_payment(payment: TrainerPayment, void: TrainerPaymentVoid | None) -> dict[str, Any]:
    return {
        "id": payment.id,
        "amount_paise": payment.amount_paise,
        "method": payment.method,
        "reference": payment.reference,
        "paid_on": payment.paid_on,
        "period_starts_on": payment.period_starts_on,
        "period_ends_on": payment.period_ends_on,
        "receipt_number": receipt_number(payment.receipt_no),
        "is_voided": void is not None,
        "void_reason": void.reason if void else None,
    }


def set_trainee_fee(
    session: Session,
    *,
    gym_id: UUID,
    user_id: UUID,
    engagement_id: UUID,
    fee_paise: int,
    fee_months: int,
    starts_on: date | None,
) -> dict[str, Any]:
    """TRN-4: the trainer sets this trainee's fee and period. The first due date can be
    chosen until the first payment; after that the paid periods decide it. Raises 404
    and 409 feature_off."""
    require_fees(gym_id)
    trainer = profiles.own_trainer(session, gym_id, user_id)
    engagement = active_engagement(session, gym_id, trainer, engagement_id)
    if _paid_until(session, engagement.id) is None:
        engagement.fee_starts_on = starts_on or engagement.fee_starts_on or _today(session, gym_id)
    engagement.fee_paise, engagement.fee_months = fee_paise, fee_months
    engagement.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=user_id,
        action="engagement.fee_set",
        entity="engagement",
        entity_id=engagement.id,
        after={"fee_paise": fee_paise, "fee_months": fee_months, "starts_on": str(engagement.fee_starts_on)},
    )
    return fee_view(session, gym_id, engagement, trainer)


# --- Payments (TRN-5) -------------------------------------------------------------------


@dataclass(frozen=True)
class PaymentIn:
    periods: int
    method: str
    reference: str | None
    paid_on: date
    idempotency_key: str


def record_payment(
    session: Session, *, gym_id: UUID, user_id: UUID, engagement_id: UUID, payment: PaymentIn
) -> dict[str, Any]:
    """TRN-5: the trainer records a training fee in cash or UPI. The amount is the fee
    times the periods, and the periods follow on from the last one paid, both worked out
    here. Sending the same idempotency key again returns the first payment (rule 4). The
    member gets a receipt on WhatsApp. Raises 404, 409 feature_off, no_fee or
    key_reused, and 422 paid_in_future."""
    require_fees(gym_id)
    # Locking the trainer serialises their receipt numbers.
    trainer = profiles.own_trainer(session, gym_id, user_id, lock=True)
    existing = session.scalars(
        select(TrainerPayment).where(TrainerPayment.idempotency_key == payment.idempotency_key)
    ).first()
    if existing is not None:
        if existing.trainer_id != trainer.id or existing.engagement_id != engagement_id:
            raise conflict("key_reused", "This payment was already recorded for someone else.")
        return _describe_payment(existing, session.get(TrainerPaymentVoid, existing.id))
    engagement = active_engagement(session, gym_id, trainer, engagement_id)
    starts_on = next_due_on(session, engagement)
    if engagement.fee_paise is None or engagement.fee_months is None or starts_on is None:
        raise conflict("no_fee", "Set this trainee's fee first.")
    if payment.paid_on > _today(session, gym_id):
        raise AppError("paid_in_future", "The payment date cannot be in the future.", 422, "paid_on")
    ends_on = members.add_months(starts_on, engagement.fee_months * payment.periods) - timedelta(days=1)
    last_no = session.scalar(select(func.max(TrainerPayment.receipt_no)).where(TrainerPayment.trainer_id == trainer.id))
    row = TrainerPayment(
        id=new_id(),
        gym_id=gym_id,
        trainer_id=trainer.id,
        engagement_id=engagement.id,
        member_id=engagement.member_id,
        amount_paise=engagement.fee_paise * payment.periods,
        method=payment.method,
        reference=(payment.reference or "").strip() or None,
        paid_on=payment.paid_on,
        period_starts_on=starts_on,
        period_ends_on=ends_on,
        receipt_no=(last_no or 0) + 1,
        idempotency_key=payment.idempotency_key,
        recorded_by=user_id,
    )
    session.add(row)
    session.flush()
    member = members.get_member(session, gym_id, engagement.member_id)
    messages.notify_member(
        session,
        gym_id=gym_id,
        member_id=member.id,
        mobile=member.mobile,
        name=member.name,
        template="trainer_fee_receipt",
        params={
            "trainer_name": trainer.name,
            "amount": format_rupees(row.amount_paise),
            "number": receipt_number(row.receipt_no),
        },
        dedupe_key=f"trainer-fee-receipt:{row.id}",
        purpose="payment",
    )
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=user_id,
        action="trainer_payment.recorded",
        entity="trainer_payment",
        entity_id=row.id,
        after={"amount_paise": row.amount_paise, "method": row.method, "ends_on": str(ends_on)},
    )
    return _describe_payment(row, None)


def void_payment(session: Session, *, gym_id: UUID, user_id: UUID, payment_id: UUID, reason: str) -> dict[str, Any]:
    """A mistaken training fee is voided with a reason, never edited or deleted (rule 3);
    its period becomes due again. Only the trainer who recorded it. Raises 404 and 409
    already_voided."""
    require_fees(gym_id)
    trainer = profiles.own_trainer(session, gym_id, user_id)
    payment = session.get(TrainerPayment, payment_id)
    if payment is None or payment.gym_id != gym_id or payment.trainer_id != trainer.id:
        raise not_found("payment")
    if session.get(TrainerPaymentVoid, payment.id) is not None:
        raise conflict("already_voided", "This payment is already voided.")
    void = TrainerPaymentVoid(payment_id=payment.id, gym_id=gym_id, reason=reason.strip(), voided_by=user_id)
    session.add(void)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=user_id,
        action="trainer_payment.voided",
        entity="trainer_payment",
        entity_id=payment.id,
        reason=void.reason,
    )
    return _describe_payment(payment, void)


# --- The member (TRN-8) and the owner's report (DSH-4) ----------------------------------


def own_training_fees(session: Session, gym_id: UUID, user_id: UUID) -> list[dict[str, Any]]:
    """The member's training fee with their current trainer, apart from the gym fee."""
    if not features_for(gym_id)["trainer_fees"]:
        return []
    rows = session.execute(
        select(Engagement, Trainer)
        .join(Trainer, Trainer.id == Engagement.trainer_id)
        .where(
            Engagement.gym_id == gym_id,
            Engagement.user_id == user_id,
            Engagement.status == "active",
            Engagement.fee_paise.is_not(None),
        )
    ).all()
    return [fee_view(session, gym_id, engagement, trainer) for engagement, trainer in rows]


@identity.privacy.exports("trainers")
def _export_trainers(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    """USR-15: who trained the person, what they shared with them, and the fees they paid."""
    records = []
    for member in members.own_records(session, user_id):
        rows = session.execute(
            select(Engagement, Trainer.name)
            .join(Trainer, Trainer.id == Engagement.trainer_id)
            .where(Engagement.member_id == member.id)
            .order_by(Engagement.proposed_at)
        ).all()
        for engagement, trainer_name in rows:
            payments = session.execute(
                select(TrainerPayment, TrainerPaymentVoid)
                .outerjoin(TrainerPaymentVoid, TrainerPaymentVoid.payment_id == TrainerPayment.id)
                .where(TrainerPayment.engagement_id == engagement.id)
                .order_by(TrainerPayment.created_at)
            ).all()
            records.append(
                {
                    "trainer": trainer_name,
                    "status": engagement.status,
                    "shares": list(engagement.shares),
                    "accepted_at": engagement.accepted_at,
                    "ended_at": engagement.ended_at,
                    "fees": [_describe_payment(payment, void) for payment, void in payments],
                }
            )
    return records


def collections(session: Session, gym_id: UUID, month: date) -> dict[str, Any]:
    """DSH-4: training fees each trainer collected in a month, voids left out, and what
    the gym pays each trainer under their arrangement (TRN-2)."""
    require_fees(gym_id)
    starts = month.replace(day=1)
    ends = members.add_months(starts, 1)
    totals = {
        trainer_id: (int(amount), int(count))
        for trainer_id, amount, count in session.execute(
            select(TrainerPayment.trainer_id, func.sum(TrainerPayment.amount_paise), func.count())
            .outerjoin(TrainerPaymentVoid, TrainerPaymentVoid.payment_id == TrainerPayment.id)
            .where(
                TrainerPayment.gym_id == gym_id,
                TrainerPayment.paid_on >= starts,
                TrainerPayment.paid_on < ends,
                TrainerPaymentVoid.payment_id.is_(None),
            )
            .group_by(TrainerPayment.trainer_id)
        )
    }
    trainers = session.scalars(select(Trainer).where(Trainer.gym_id == gym_id).order_by(Trainer.name))
    rows = []
    for trainer in trainers:
        collected, count = totals.get(trainer.id, (0, 0))
        if trainer.left_at is not None and not count:
            continue
        rows.append(
            {
                "trainer_id": trainer.id,
                "name": trainer.name,
                "arrangement": trainer.pay_arrangement,
                "receiver": rules.fee_receiver(trainer.pay_arrangement),
                "collected_paise": collected,
                "payments": count,
                "gym_pays_paise": rules.gym_pays_trainer(
                    trainer.pay_arrangement, trainer.fixed_monthly_paise, trainer.share_percent, collected
                ),
            }
        )
    return {
        "month": starts,
        "trainers": rows,
        "collected_paise": sum(r["collected_paise"] for r in rows),
        "gym_pays_paise": sum(r["gym_pays_paise"] for r in rows),
    }


@dataclass(frozen=True)
class FeeDue:
    member_id: UUID
    trainer_name: str
    amount_paise: int
    due_on: date


def fees_due_between(session: Session, gym_id: UUID, start: date, end: date) -> list[FeeDue]:
    """TRN-8: training fees falling due in a window, for the reminders job."""
    if not features_for(gym_id)["trainer_fees"]:
        return []
    found = []
    rows = session.execute(
        select(Engagement, Trainer.name)
        .join(Trainer, Trainer.id == Engagement.trainer_id)
        .where(Engagement.gym_id == gym_id, Engagement.status == "active", Engagement.fee_paise.is_not(None))
    ).all()
    for engagement, trainer_name in rows:
        due_on = next_due_on(session, engagement)
        if due_on is not None and start <= due_on <= end:
            found.append(FeeDue(engagement.member_id, trainer_name, int(engagement.fee_paise or 0), due_on))
    return found
