from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class LocationIn(BaseModel):
    # Used once for a distance and dropped: never stored or logged (ATT-20).
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(ge=0)


class VisitOut(BaseModel):
    id: UUID
    started_at: datetime
    visit_on: date
    method: str
    member_status: str
    recorded_by_name: str | None
    is_counted: bool
    cancel_kind: str | None
    cancel_reason: str | None
    original_started_at: datetime | None
    correction_reason: str | None


class LocationResult(BaseModel):
    result: Literal["checked_in", "already_checked_in", "undone", "too_far", "not_accurate", "closed", "off"]
    visit: VisitOut | None


class ManualIn(BaseModel):
    member_id: UUID


class ManualResult(BaseModel):
    is_new_visit: bool
    visit: VisitOut


class CorrectionIn(BaseModel):
    action: Literal["remove", "move"]
    reason: str = Field(min_length=1, max_length=300)
    started_at: datetime | None = None


class Productivity(BaseModel):
    percent: int | None
    visited_days: int
    open_days: int
    group: Literal["regular", "irregular", "rarely"] | None


class MemberVisits(BaseModel):
    visits: list[VisitOut]
    productivity: Productivity


class OwnVisits(BaseModel):
    month: date
    visit_days: list[date]
    today: VisitOut | None
    productivity: Productivity
