from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class MessageOut(BaseModel):
    id: UUID
    member_id: UUID | None
    member_name: str | None
    to_mobile: str
    template: str
    purpose: str
    status: str
    error: str | None
    created_at: datetime
    sent_at: datetime | None
    delivered_at: datetime | None
    read_at: datetime | None


class MessageList(BaseModel):
    items: list[MessageOut]
    next_before: datetime | None
