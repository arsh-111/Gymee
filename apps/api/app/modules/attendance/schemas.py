from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field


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
    # Proposed ATT-21, ATT-22: when the member left, how that was known, and the minutes
    # spent; all None when the visit was never checked out.
    ended_at: datetime | None
    end_method: Literal["scan", "member", "staff"] | None
    minutes: int | None


class TimeSummary(BaseModel):
    total_minutes: int
    timed_visits: int
    untimed_visits: int
    average_minutes: int | None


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
    # APP-3. The streak and weekly average are about now, whichever month is shown.
    visits_this_month: int
    streak_weeks: int
    weekly_average: float | None
    # Proposed ATT-22: time in the gym this month, and the month's visits with times.
    time: TimeSummary
    visits: list[VisitOut]


# --- Entrance codes and devices (B8) ---------------------------------------------


class QrKeyIn(BaseModel):
    # An uncompressed P-256 public key, base64url. The private key never leaves the phone.
    public_key: str = Field(min_length=80, max_length=100)


class QrKeyOut(BaseModel):
    credential_id: UUID | None
    server_time: datetime
    refresh_seconds: int
    max_age_seconds: int


class CardOut(BaseModel):
    # MEM-8: shown once to print. Only its hash is kept; printing again makes a new card.
    code: str


class RfidIn(BaseModel):
    number: str = Field(min_length=1, max_length=40)


class RfidCardOut(BaseModel):
    is_linked: bool
    linked_at: datetime | None


class FlaggedScanOut(BaseModel):
    id: UUID
    scanned_at: datetime
    flag: str
    member_id: UUID | None
    member_name: str | None
    device_name: str | None


class DeviceQrKey(BaseModel):
    credential_id: UUID
    public_key: str


class DeviceMemberOut(BaseModel):
    id: UUID
    name: str
    photo_key: str | None
    photo_url: str | None
    ends_on: date | None
    status: str
    qr_keys: list[DeviceQrKey]
    card_hashes: list[str]


class SyncMembersOut(BaseModel):
    members: list[DeviceMemberOut]
    removed: list[UUID]
    cursor: str | None
    is_full: bool
    server_time: datetime
    clock_offset_ms: int
    code_max_age_seconds: int


class DeviceScanIn(BaseModel):
    scan_id: UUID
    scanned_at: AwareDatetime
    code: str = Field(max_length=200)


class SyncScansIn(BaseModel):
    device_time: AwareDatetime | None = None
    app_version: str | None = Field(default=None, max_length=40)
    pending_scans: int | None = Field(default=None, ge=0)
    scans: list[DeviceScanIn] = Field(max_length=100)


class ScanAnswer(BaseModel):
    scan_id: UUID
    result: Literal["saved", "duplicate", "flagged"]
    flag: str | None


class SyncScansOut(BaseModel):
    results: list[ScanAnswer]
    server_time: datetime
    clock_offset_ms: int
