from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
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
