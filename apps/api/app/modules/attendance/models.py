from datetime import date, datetime
from uuid import UUID

from sqlalchemy import DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Visit(Base):
    """One visit, made of scans within VISIT_MERGE_HOURS of its start (ATT-3)."""

    __tablename__ = "visits"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    visit_on: Mapped[date]
    method: Mapped[str] = mapped_column(Text)
    member_status: Mapped[str] = mapped_column(Text)
    recorded_by: Mapped[UUID | None]
    recorded_by_name: Mapped[str | None] = mapped_column(Text)
    original_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    corrected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    correction_reason: Mapped[str | None] = mapped_column(Text)
    corrected_by_name: Mapped[str | None] = mapped_column(Text)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_kind: Mapped[str | None] = mapped_column(Text)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    cancelled_by_name: Mapped[str | None] = mapped_column(Text)
    # When the member left: a later scan, their own check-out or the front desk. None
    # means the length of the visit is not known.
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_method: Mapped[str | None] = mapped_column(Text)
    ended_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Scan(Base):
    """One check-in event. Never edited (rule 3) and never holds coordinates (ATT-20)."""

    __tablename__ = "scans"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID | None]
    method: Mapped[str] = mapped_column(Text)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    client_key: Mapped[str] = mapped_column(Text)
    device_id: Mapped[UUID | None]
    recorded_by: Mapped[UUID | None]
    recorded_by_name: Mapped[str | None] = mapped_column(Text)
    visit_id: Mapped[UUID | None]
    credential_id: Mapped[UUID | None]
    # Set when a device scan could not be counted; such a scan has no visit (B8).
    flag: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MemberCredential(Base):
    """A member's QR public key or printed card hash (B8, MEM-8). Cancelled, never deleted."""

    __tablename__ = "member_credentials"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID]
    kind: Mapped[str] = mapped_column(Text)
    public_key: Mapped[str | None] = mapped_column(Text)
    card_hash: Mapped[str | None] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
