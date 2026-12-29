from datetime import date, datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Member(Base):
    __tablename__ = "members"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    user_id: Mapped[UUID | None]
    name: Mapped[str] = mapped_column(Text)
    mobile: Mapped[str] = mapped_column(Text)
    photo_key: Mapped[str | None] = mapped_column(Text)
    date_of_birth: Mapped[date | None]
    emergency_name: Mapped[str | None] = mapped_column(Text)
    emergency_mobile: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    gender: Mapped[str | None] = mapped_column(Text)
    joined_on: Mapped[date]
    profile_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status_cached: Mapped[str] = mapped_column(Text, default="pending_payment")
    last_visit_on: Mapped[date | None]
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_removed: Mapped[bool] = mapped_column(default=False)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_reason: Mapped[str | None] = mapped_column(Text)
    # MSG-7: no offers until the member says yes.
    promo_opt_out: Mapped[bool] = mapped_column(default=True)
    # Moved by database triggers on any change an entrance device shows (ATT-10).
    sync_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(default=1)


class Membership(Base):
    """One paid (or to-be-paid) period of a plan."""

    __tablename__ = "memberships"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID]
    plan_id: Mapped[UUID]
    plan_version_id: Mapped[UUID]
    price_paise: Mapped[int] = mapped_column(BigInteger)
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    is_current: Mapped[bool] = mapped_column(default=True)
    is_activated: Mapped[bool] = mapped_column(default=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    balance_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    balance_due_on: Mapped[date | None]
    source: Mapped[str] = mapped_column(Text, default="new")
    start_reason: Mapped[str | None] = mapped_column(Text)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Freeze(Base):
    __tablename__ = "freezes"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    membership_id: Mapped[UUID]
    member_id: Mapped[UUID]
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    days: Mapped[int]
    reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
