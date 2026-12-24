from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, SmallInteger, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Message(Base):
    """One outgoing message and its delivery status (MSG-5). The wording is not kept,
    except encrypted and briefly for an SMS copy (MSG-6)."""

    __tablename__ = "messages"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    gym_id: Mapped[UUID]
    member_id: Mapped[UUID | None]
    to_mobile: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(Text, default="whatsapp")
    template: Mapped[str] = mapped_column(Text)
    purpose: Mapped[str] = mapped_column(Text)
    dedupe_key: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="queued")
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    provider_message_id: Mapped[str | None] = mapped_column(Text)
    cost_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # MSG-6: encrypted message details, kept briefly so a failed message can go by SMS.
    fallback_params: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
