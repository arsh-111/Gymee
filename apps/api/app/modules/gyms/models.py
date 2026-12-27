from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Gym(Base):
    __tablename__ = "gyms"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    city: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="setup")
    timezone: Mapped[str] = mapped_column(Text, default="Asia/Kolkata")
    address: Mapped[str | None] = mapped_column(Text)
    contact_number: Mapped[str | None] = mapped_column(Text)
    receipt_name: Mapped[str | None] = mapped_column(Text)
    receipt_prefix: Mapped[str | None] = mapped_column(Text)
    gst_number: Mapped[str | None] = mapped_column(Text)
    upi_id: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    checkin_radius_m: Mapped[int] = mapped_column(default=100)
    location_outline: Mapped[list[list[float]] | None] = mapped_column(JSONB)
    is_location_checkin_on: Mapped[bool] = mapped_column(default=True)
    opens_at: Mapped[time] = mapped_column(default=time(6, 0))
    closes_at: Mapped[time] = mapped_column(default=time(22, 0))
    closed_weekdays: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), default=lambda: [6])
    reminder_days: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), default=lambda: [7, 3, 0])
    inactive_after_days: Mapped[int] = mapped_column(default=30)
    regular_percent: Mapped[int] = mapped_column(default=60)
    irregular_percent: Mapped[int] = mapped_column(default=30)
    join_code: Mapped[str | None] = mapped_column(Text, unique=True)
    is_join_code_on: Mapped[bool] = mapped_column(default=True)
    setup_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_until: Mapped[date | None]
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(default=1)


class GymRole(Base):
    __tablename__ = "gym_roles"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    user_id: Mapped[UUID]
    role: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text)
    mobile: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Invitation(Base):
    __tablename__ = "invitations"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    mobile: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    # The record this invitation completes, such as the member or trainer row.
    subject_id: Mapped[UUID | None]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    declined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JoinRequest(Base):
    """USR-3, USR-4: a person asks to join with the gym's code. Holds only what the
    person chose to share."""

    __tablename__ = "join_requests"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    user_id: Mapped[UUID]
    route: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    mobile: Mapped[str] = mapped_column(Text)
    date_of_birth: Mapped[date | None]
    status: Mapped[str] = mapped_column(Text, default="open")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    member_id: Mapped[UUID | None]
    decided_by: Mapped[UUID | None]
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GymOpeningRule(Base):
    __tablename__ = "gym_opening_rules"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    effective_from: Mapped[date]
    closed_weekdays: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    opens_at: Mapped[time]
    closes_at: Mapped[time]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Device(Base):
    """An entrance device (AUTH-6, ATT-13, ATT-14). Only its token's hash is kept."""

    __tablename__ = "devices"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    name: Mapped[str] = mapped_column(Text)
    token_hash: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="active")
    app_version: Mapped[str | None] = mapped_column(Text)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    clock_offset_ms: Mapped[int | None] = mapped_column(BigInteger)
    pending_scans: Mapped[int | None]
    created_by: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by_name: Mapped[str | None] = mapped_column(Text)
