from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Payment(Base):
    """Never edited or deleted (rule 3); voids and refunds are PaymentAdjustment rows."""

    __tablename__ = "payments"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID]
    membership_id: Mapped[UUID | None]
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    method: Mapped[str] = mapped_column(Text)
    paid_on: Mapped[date]
    reference: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(Text)
    is_flagged: Mapped[bool] = mapped_column(default=False)
    flag_reason: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[UUID | None]
    recorded_by_name: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PaymentAdjustment(Base):
    __tablename__ = "payment_adjustments"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    payment_id: Mapped[UUID]
    kind: Mapped[str] = mapped_column(Text)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    method: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    recorded_by: Mapped[UUID | None]
    recorded_by_name: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    payment_id: Mapped[UUID]
    number: Mapped[int]
    number_text: Mapped[str] = mapped_column(Text)
    is_tax_invoice: Mapped[bool]
    seller: Mapped[dict[str, Any]] = mapped_column(JSONB)
    buyer: Mapped[dict[str, Any]] = mapped_column(JSONB)
    lines: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InvoiceFile(Base):
    __tablename__ = "invoice_files"

    invoice_id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    storage_key: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PaymentLink(Base):
    """PAY-6: a gateway link to pay what was owed when it was made."""

    __tablename__ = "payment_links"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID]
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    provider_link_id: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="created")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID | None]
    payment_id: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Mandate(Base):
    """PAY-7: a member's UPI AutoPay approval. Debits run only while it is active."""

    __tablename__ = "mandates"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID]
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(Text, default="pending")
    approval_url: Mapped[str] = mapped_column(Text)
    provider_request_id: Mapped[str] = mapped_column(Text)
    provider_order_id: Mapped[str | None] = mapped_column(Text)
    provider_customer_id: Mapped[str | None] = mapped_column(Text)
    provider_token_id: Mapped[str | None] = mapped_column(Text)
    approval_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MandateDebit(Base):
    """One AutoPay debit for one due date."""

    __tablename__ = "mandate_debits"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    mandate_id: Mapped[UUID]
    member_id: Mapped[UUID]
    due_on: Mapped[date]
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(Text, default="requesting")
    provider_order_id: Mapped[str | None] = mapped_column(Text)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    payment_id: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
