from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query
from fastapi.responses import Response

from app.core.context import GymContext, MemberOnly, OwnerOnly, Staff
from app.core.errors import forbidden
from app.modules.billing import schemas
from app.modules.billing import service as billing
from app.modules.members import service as members

router = APIRouter(tags=["billing"])

IdempotencyKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


def _actor(ctx: GymContext) -> billing.Actor:
    return billing.Actor(user_id=ctx.user_id, name=ctx.name, is_owner=ctx.has("owner"))


@router.post("/payments", response_model=schemas.PaymentOut, status_code=201)
def record_payment(body: schemas.PaymentIn, ctx: Staff, idempotency_key: IdempotencyKey) -> schemas.PaymentOut:
    """PAY-1. Sending the same Idempotency-Key again returns the first payment (B5)."""
    request = billing.PaymentRequest(idempotency_key=idempotency_key, **body.model_dump())
    payment = billing.record_payment(ctx.session, gym_id=ctx.gym_id, actor=_actor(ctx), request=request)
    return schemas.PaymentOut.model_validate(billing.payment_detail(ctx.session, ctx.gym_id, payment.id))


@router.get("/payments", response_model=schemas.PaymentList)
def list_payments(
    ctx: Staff,
    from_on: Annotated[date | None, Query(alias="from")] = None,
    to_on: Annotated[date | None, Query(alias="to")] = None,
) -> schemas.PaymentList:
    """Owners see any range. Front desk see today's collection only (Part A permissions)."""
    today = members.gym_facts(ctx.session, ctx.gym_id).today
    start, end = from_on or today, to_on or today
    if not ctx.has("owner") and (start, end) != (today, today):
        raise forbidden()
    return schemas.PaymentList.model_validate(billing.list_payments(ctx.session, ctx.gym_id, from_on=start, to_on=end))


@router.get("/payments/export", response_class=Response)
def export_payments(
    ctx: OwnerOnly, from_on: Annotated[date, Query(alias="from")], to_on: Annotated[date, Query(alias="to")]
) -> Response:
    data = billing.export_payments(ctx.session, ctx.gym_id, from_on=from_on, to_on=to_on)
    name = f"payments-{from_on.isoformat()}-to-{to_on.isoformat()}.xlsx"
    return Response(
        data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/payments/{payment_id}", response_model=schemas.PaymentOut)
def read_payment(payment_id: UUID, ctx: Staff) -> schemas.PaymentOut:
    return schemas.PaymentOut.model_validate(billing.payment_detail(ctx.session, ctx.gym_id, payment_id))


@router.post("/payments/{payment_id}/void", response_model=schemas.PaymentOut)
def void_payment(payment_id: UUID, body: schemas.VoidIn, ctx: OwnerOnly) -> schemas.PaymentOut:
    billing.void_payment(ctx.session, gym_id=ctx.gym_id, actor=_actor(ctx), payment_id=payment_id, reason=body.reason)
    return schemas.PaymentOut.model_validate(billing.payment_detail(ctx.session, ctx.gym_id, payment_id))


@router.post("/payments/{payment_id}/refund", response_model=schemas.PaymentOut)
def refund_payment(payment_id: UUID, body: schemas.RefundIn, ctx: OwnerOnly) -> schemas.PaymentOut:
    billing.refund_payment(
        ctx.session,
        gym_id=ctx.gym_id,
        actor=_actor(ctx),
        payment_id=payment_id,
        amount_paise=body.amount_paise,
        method=body.method,
        reason=body.reason,
    )
    return schemas.PaymentOut.model_validate(billing.payment_detail(ctx.session, ctx.gym_id, payment_id))


@router.get("/members/{member_id}/payments", response_model=list[schemas.PaymentOut])
def member_payments(member_id: UUID, ctx: Staff) -> list[schemas.PaymentOut]:
    return [schemas.PaymentOut.model_validate(p) for p in billing.member_payments(ctx.session, ctx.gym_id, member_id)]


@router.get("/members/{member_id}/payment-quote", response_model=schemas.PaymentQuote)
def payment_quote(member_id: UUID, ctx: Staff, plan_id: UUID | None = None) -> schemas.PaymentQuote:
    return schemas.PaymentQuote.model_validate(billing.payment_quote(ctx.session, ctx.gym_id, member_id, plan_id))


def _pdf(data: bytes, number: str) -> Response:
    return Response(
        data, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="receipt-{number}.pdf"'}
    )


@router.get("/invoices/{invoice_id}/pdf", response_class=Response)
def invoice_pdf(invoice_id: UUID, ctx: Staff) -> Response:
    invoice = billing.get_invoice(ctx.session, ctx.gym_id, invoice_id)
    return _pdf(billing.receipt_file(ctx.session, ctx.gym_id, invoice), invoice.number_text)


@router.get("/me/fees", response_model=schemas.OwnFees)
def own_fees(ctx: MemberOnly) -> schemas.OwnFees:
    """APP-2: the member's plan, days left, next payment, and payments with receipts."""
    return schemas.OwnFees.model_validate(billing.own_fees(ctx.session, ctx.gym_id, ctx.user_id))


@router.get("/me/invoices/{invoice_id}/pdf", response_class=Response)
def own_invoice_pdf(invoice_id: UUID, ctx: MemberOnly) -> Response:
    invoice = billing.invoice_for_member(ctx.session, ctx.gym_id, invoice_id, ctx.user_id)
    return _pdf(billing.receipt_file(ctx.session, ctx.gym_id, invoice), invoice.number_text)
