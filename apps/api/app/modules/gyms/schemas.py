from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class GymRegistrationRequest(BaseModel):
    code: str = Field(max_length=40, examples=["ironhouse-pune"])
    name: str = Field(max_length=120)
    city: str = Field(max_length=80)
    state: str = Field(max_length=80)
    owner_name: str = Field(max_length=120)
    owner_mobile: str = Field(max_length=20)
    owner_email: str | None = Field(default=None, max_length=200)


class GymRegistrationResult(BaseModel):
    gym_id: UUID
    code: str
    is_new: bool
    invitation_link: str | None


class PlatformGym(BaseModel):
    id: UUID
    code: str
    name: str
    city: str
    state: str
    status: str
    created_at: datetime
    # GYM-6: a pause ends by itself at the start of this day; empty means until lifted.
    suspended_until: date | None = None


class SuspendRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
    # GYM-6: the gym's own date the pause ends on, after today; empty means until lifted.
    until: date | None = None


class CloseRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class GymStatus(BaseModel):
    gym_id: UUID
    status: str
    suspended_until: date | None = None


class InvitationLink(BaseModel):
    invitation_link: str


class InvitationView(BaseModel):
    gym_name: str
    gym_city: str
    role: str
    name: str
    mobile_masked: str
    state: str
    needs_password: bool


class InvitationAcceptRequest(BaseModel):
    code: str = Field(min_length=4, max_length=8)
    password: str | None = Field(default=None, max_length=200)


class StaffMember(BaseModel):
    role_id: UUID
    user_id: UUID
    name: str
    mobile: str
    role: str
    since: datetime


class StaffInvitation(BaseModel):
    invitation_id: UUID
    name: str
    mobile: str
    role: str
    expires_at: datetime
    is_expired: bool


class StaffList(BaseModel):
    staff: list[StaffMember]
    invited: list[StaffInvitation]


class StaffInviteRequest(BaseModel):
    name: str = Field(max_length=120)
    mobile: str = Field(max_length=20)


class Done(BaseModel):
    ok: bool = True


class GymSettings(BaseModel):
    code: str
    name: str
    city: str
    state: str
    timezone: str
    status: str
    address: str | None
    contact_number: str | None
    receipt_name: str | None
    receipt_prefix: str | None
    gst_number: str | None
    upi_id: str | None
    opens_at: time
    closes_at: time
    closed_weekdays: list[int]
    reminder_days: list[int]
    inactive_after_days: int
    regular_percent: int
    irregular_percent: int
    latitude: float | None
    longitude: float | None
    checkin_radius_m: int
    is_location_checkin_on: bool
    # ATT-19: corners in order around the gym, [[latitude, longitude], ...], or none.
    location_outline: list[list[float]] | None = None
    outline_max_points: int
    version: int


class GymSettingsIn(BaseModel):
    version: int
    name: str | None = Field(default=None, max_length=120)
    address: str | None = Field(default=None, max_length=300)
    contact_number: str | None = Field(default=None, max_length=20)
    receipt_name: str | None = Field(default=None, max_length=120)
    receipt_prefix: str | None = Field(default=None, max_length=10, pattern=r"^[A-Za-z0-9-]*$")
    gst_number: str | None = Field(default=None, max_length=15)
    upi_id: str | None = Field(default=None, max_length=100)
    opens_at: time | None = None
    closes_at: time | None = None
    closed_weekdays: list[int] | None = None
    reminder_days: list[int] | None = None
    inactive_after_days: int | None = None
    regular_percent: int | None = None
    irregular_percent: int | None = None


class LocationIn(BaseModel):
    latitude: float | None = None
    longitude: float | None = None
    checkin_radius_m: int = 100
    is_location_checkin_on: bool = True
    # ATT-19: corners in order around the gym as [latitude, longitude] pairs. When given, it
    # replaces the single position. At most 50 here; the gym's own limit is a setting.
    outline: list[tuple[float, float]] | None = Field(default=None, max_length=50)


class SetupChecklist(BaseModel):
    steps: dict[str, bool]
    can_add_members: bool
    is_complete: bool


class DeviceOut(BaseModel):
    id: UUID
    name: str
    status: str
    app_version: str | None
    last_sync_at: datetime | None
    clock_offset_ms: int | None
    is_clock_wrong: bool
    pending_scans: int | None
    created_at: datetime
    cancelled_at: datetime | None
    cancelled_by_name: str | None


class DeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class DeviceAdded(BaseModel):
    device: DeviceOut
    # Shown once, to open the entrance screen on the device; only its hash is kept.
    token: str


# --- Joining a gym (USR-3 to USR-6) ------------------------------------------------


class CodeLookupIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)


class CodedGymOut(BaseModel):
    """Only the name and city, so the person can confirm it is their gym (USR-3)."""

    name: str
    city: str
    state: str


class OwnJoinRequest(BaseModel):
    id: UUID
    gym_id: UUID
    gym_name: str
    gym_city: str
    status: Literal["open", "approved", "declined", "cancelled", "expired"]
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None


class JoinRequestOut(BaseModel):
    """What the owner sees: what the person chose to share, and when it expires."""

    id: UUID
    name: str
    mobile: str
    date_of_birth: date | None
    route: str
    created_at: datetime
    expires_at: datetime


class JoinCodeOut(BaseModel):
    code: str
    is_on: bool
    link: str


class JoinCodeSwitch(BaseModel):
    is_on: bool
