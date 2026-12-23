from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class LastCall(BaseModel):
    outcome: str
    note: str | None
    called_by_name: str
    created_at: datetime


class CallListItem(BaseModel):
    member_id: UUID
    name: str
    mobile: str
    ended_on: date
    days_overdue: int
    overdue_message_status: str | None
    last_call: LastCall | None


class CallList(BaseModel):
    items: list[CallListItem]


class CallNoteIn(BaseModel):
    outcome: Literal["will_pay", "no_answer", "not_coming_back", "other"]
    note: str | None = Field(default=None, max_length=500)


class PromotionsIn(BaseModel):
    allowed: bool
