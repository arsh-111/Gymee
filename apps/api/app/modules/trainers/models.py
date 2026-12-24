from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Trainer(Base):
    __tablename__ = "trainers"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    user_id: Mapped[UUID | None]
    name: Mapped[str] = mapped_column(Text)
    mobile: Mapped[str] = mapped_column(Text)
    speciality: Mapped[str] = mapped_column(Text)
    joined_on: Mapped[date]
    pay_arrangement: Mapped[str] = mapped_column(Text, default="none")
    fixed_monthly_paise: Mapped[int | None] = mapped_column(Integer)
    share_percent: Mapped[int | None] = mapped_column(SmallInteger)
    fee_paise: Mapped[int | None] = mapped_column(Integer)
    fee_months: Mapped[int | None] = mapped_column(SmallInteger)
    upi_id: Mapped[str | None] = mapped_column(Text)
    introduction: Mapped[str | None] = mapped_column(Text)
    photo_key: Mapped[str | None] = mapped_column(Text)
    experience_years: Mapped[int | None] = mapped_column(SmallInteger)
    languages: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    available_hours: Mapped[str | None] = mapped_column(Text)
    gender: Mapped[str | None] = mapped_column(Text)
    emergency_name: Mapped[str | None] = mapped_column(Text)
    emergency_mobile: Mapped[str | None] = mapped_column(Text)
    certificates: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    profile_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(default=1)


class Engagement(Base):
    __tablename__ = "engagements"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    trainer_id: Mapped[UUID]
    member_id: Mapped[UUID]
    user_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(Text)
    shares: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(Text)
    fee_paise: Mapped[int | None] = mapped_column(Integer)
    fee_months: Mapped[int | None] = mapped_column(SmallInteger)
    fee_starts_on: Mapped[date | None]
    version: Mapped[int] = mapped_column(default=1)


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    engagement_id: Mapped[UUID]
    user_id: Mapped[UUID]
    trainer_name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    exercise: Mapped[str | None] = mapped_column(Text)
    sets: Mapped[int | None] = mapped_column(SmallInteger)
    reps: Mapped[int | None] = mapped_column(SmallInteger)
    seconds: Mapped[int | None] = mapped_column(SmallInteger)
    weight_g: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    due_on: Mapped[date]
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comment: Mapped[str | None] = mapped_column(Text)
    batch_id: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AssignmentTemplate(Base):
    __tablename__ = "assignment_templates"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    trainer_id: Mapped[UUID]
    name: Mapped[str] = mapped_column(Text)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TrainerPayment(Base):
    """TRN-5: a training fee the trainer received. Append-only (rule 3)."""

    __tablename__ = "trainer_payments"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    trainer_id: Mapped[UUID]
    engagement_id: Mapped[UUID]
    member_id: Mapped[UUID]
    amount_paise: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(Text)
    reference: Mapped[str | None] = mapped_column(Text)
    paid_on: Mapped[date]
    period_starts_on: Mapped[date]
    period_ends_on: Mapped[date]
    receipt_no: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(Text)
    recorded_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TrainerPaymentVoid(Base):
    __tablename__ = "trainer_payment_voids"

    payment_id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    reason: Mapped[str] = mapped_column(Text)
    voided_by: Mapped[UUID]
    voided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DietPreference(Base):
    """APP-6: the person's food preference, allergies and foods avoided."""

    __tablename__ = "diet_preferences"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    food_preference: Mapped[str] = mapped_column(Text)
    allergies: Mapped[str] = mapped_column(Text, default="")
    foods_avoided: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DietPlan(Base):
    """APP-6: one version of a trainer's diet plan for a trainee."""

    __tablename__ = "diet_plans"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    engagement_id: Mapped[UUID]
    user_id: Mapped[UUID]
    trainer_name: Mapped[str] = mapped_column(Text)
    meals: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
