from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Date, DateTime, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class FitnessProfile(Base):
    """USR-10: the five answers. Belongs to the person; staff never read it (B11)."""

    __tablename__ = "fitness_profiles"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    goal: Mapped[str] = mapped_column(Text)
    experience: Mapped[str] = mapped_column(Text)
    days_per_week: Mapped[int] = mapped_column(SmallInteger)
    equipment: Mapped[str] = mapped_column(Text)
    conditions: Mapped[list[str]] = mapped_column(ARRAY(Text))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(default=1)


class Exercise(Base):
    """EXL-1 to EXL-13: one library exercise. Hidden until approved (rule 7, EXL-8)."""

    __tablename__ = "exercises"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    draft: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, default="waiting")
    approved_by: Mapped[UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(default=1)


class ScheduleTemplate(Base):
    """USR-10, APP-7: a reviewed weekly template of movement patterns."""

    __tablename__ = "schedule_templates"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, default="waiting")
    approved_by: Mapped[UUID | None] = mapped_column()
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Schedule(Base):
    """USR-10, USR-11: the person's weekly schedule; one per person."""

    __tablename__ = "schedules"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    days: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(default=1)


class WorkoutLog(Base):
    """USR-12: one workout. The id comes from the phone so an upload repeated after being
    offline is still one workout (rule 4)."""

    __tablename__ = "workouts"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column()
    performed_on: Mapped[date] = mapped_column(Date)
    day_name: Mapped[str | None] = mapped_column(Text)
    sets: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BodyMeasurement(Base):
    """APP-4: weight and measurements for one day, in whole grams and millimetres."""

    __tablename__ = "body_measurements"

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    measured_on: Mapped[date] = mapped_column(Date, primary_key=True)
    weight_g: Mapped[int | None] = mapped_column()
    waist_mm: Mapped[int | None] = mapped_column()
    chest_mm: Mapped[int | None] = mapped_column()
    arm_mm: Mapped[int | None] = mapped_column()
    hips_mm: Mapped[int | None] = mapped_column()
    thigh_mm: Mapped[int | None] = mapped_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
