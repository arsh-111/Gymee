from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Method = Literal["cash", "upi", "card", "bank_transfer"]


class PaymentIn(BaseModel):
    member_id: UUID
    amount_paise: int = Field(gt=0, le=100_000_000)
    method: Method
    paid_on: date
    reference: str | None = Field(default=None, max_length=60)
    plan_id: UUID | None = None
    starts_on: date | None = None
    start_reason: str | None = Field(default=None, max_length=300)
    activate: bool = True
    balance_due_on: date | None = None
    note: str | None = Field(default=None, max_length=300)


class AdjustmentOut(BaseModel):
    kind: str
    amount_paise: int
    reason: str
    recorded_by_name: str
    created_at: datetime


class PaymentOut(BaseModel):
    id: UUID
    member_id: UUID
    member_name: str
    amount_paise: int
    method: str
    paid_on: date
    reference: str | None
    is_flagged: bool
    flag_reason: str | None
    recorded_by_name: str
    created_at: datetime
    status: Literal["confirmed", "voided", "refunded"]
    refunded_paise: int
    receipt_number: str | None
    invoice_id: UUID | None
    adjustments: list[AdjustmentOut]


class PaymentList(BaseModel):
    items: list[PaymentOut]
    collected_paise: int
    count: int


class PaymentQuote(BaseModel):
    kind: Literal["first_payment", "balance", "renewal", "already_renewed"]
    plan_id: UUID
    plan_name: str
    amount_paise: int
    suggested_starts_on: date
    ends_on: date


class VoidIn(BaseModel):
    reason: str = Field(min_length=1, max_length=300)


class RefundIn(BaseModel):
    amount_paise: int = Field(gt=0)
    method: Method
    reason: str = Field(min_length=1, max_length=300)


class OwnPeriod(BaseModel):
    plan_name: str
    price_paise: int
    starts_on: date
    ends_on: date
    is_activated: bool
    balance_paise: int
    balance_due_on: date | None
    days_left: int


class OwnPayment(BaseModel):
    id: UUID
    amount_paise: int
    refunded_paise: int
    method: str
    paid_on: date
    status: str
    receipt_number: str | None
    invoice_id: UUID | None


class PaymentLinkOut(BaseModel):
    """PAY-6: where to pay. The amount was decided by the server."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    url: str
    amount_paise: int
    expires_at: datetime
    status: str


class AutopayOut(BaseModel):
    """PAY-7: the member's latest AutoPay. approval_url while it waits for approval."""

    id: UUID
    status: str
    amount_paise: int
    fee_paise: int | None
    approval_url: str | None
    needs_new_approval: bool


class OwnFees(BaseModel):
    status: str
    current_period: OwnPeriod | None
    next_payment: PaymentQuote | None
    payments: list[OwnPayment]
    can_pay_online: bool
    can_use_autopay: bool
    autopay: AutopayOut | None
