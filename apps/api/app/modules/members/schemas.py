from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class MemberIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    mobile: str = Field(min_length=10, max_length=16)
    plan_id: UUID
    starts_on: date
    date_of_birth: date | None = None


class MemberEdit(BaseModel):
    version: int
    name: str | None = Field(default=None, min_length=1, max_length=120)
    mobile: str | None = Field(default=None, min_length=10, max_length=16)
    date_of_birth: date | None = None
    emergency_name: str | None = Field(default=None, max_length=120)
    emergency_mobile: str | None = Field(default=None, max_length=16)
    email: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=300)
    gender: str | None = Field(default=None, max_length=30)
    promo_opt_out: bool | None = None


class ReasonIn(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class MemberRow(BaseModel):
    id: UUID
    name: str
    mobile: str
    photo_url: str | None
    status: str
    ends_on: date | None
    last_visit_on: date | None
    is_profile_complete: bool
    balance_paise: int


class MemberPage(BaseModel):
    items: list[MemberRow]
    next_cursor: str | None


class PeriodOut(BaseModel):
    id: UUID
    plan_id: UUID
    plan_name: str
    price_paise: int
    starts_on: date
    ends_on: date
    is_activated: bool
    is_current: bool
    balance_paise: int
    balance_due_on: date | None
    source: str
    is_cancelled: bool
    days_left: int


class FreezeOut(BaseModel):
    id: UUID
    starts_on: date
    ends_on: date
    days: int
    reason: str | None


class MemberOut(BaseModel):
    id: UUID
    name: str
    mobile: str
    photo_url: str | None
    date_of_birth: date | None
    emergency_name: str | None
    emergency_mobile: str | None
    email: str | None
    address: str | None
    gender: str | None
    joined_on: date
    has_account: bool
    is_profile_complete: bool
    status: str
    last_visit_on: date | None
    is_removed: bool
    left_at: datetime | None
    promo_opt_out: bool
    version: int
    current_period: PeriodOut | None
    periods: list[PeriodOut]
    freezes: list[FreezeOut]


class ImportRowError(BaseModel):
    line: int
    name: str
    messages: list[str]


class ImportCheck(BaseModel):
    total: int
    ready: int
    existing: int
    errors: list[ImportRowError]


class ImportResult(BaseModel):
    added: int
    skipped: int


class OwnProfileIn(BaseModel):
    date_of_birth: date
    emergency_name: str = Field(min_length=1, max_length=120)
    emergency_mobile: str = Field(min_length=10, max_length=16)
    email: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=300)
    gender: str | None = Field(default=None, max_length=30)
    accepted_notice: bool
    allow_promotions: bool = False
    # Needed under 18, until a parent has agreed.
    parent_mobile: str | None = Field(default=None, max_length=20)


class OwnProfile(BaseModel):
    name: str
    mobile: str
    date_of_birth: date | None
    emergency_name: str | None
    emergency_mobile: str | None
    email: str | None
    address: str | None
    gender: str | None
    promo_opt_out: bool
    is_profile_complete: bool


class InvitationSent(BaseModel):
    is_sent: bool


class ProfileSaved(InvitationSent):
    # Under 18: nothing is saved yet. The parent has been asked; save again once they agree.
    is_waiting_for_parent: bool = False


class FreezeIn(BaseModel):
    starts_on: date
    days: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=300)


# --- Joining a gym (USR-3, USR-4, USR-8) --------------------------------------------


class JoinIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    # 'link' when the code came in the gym's link or poster, so the owner knows the route.
    route: Literal["code", "link"] = "code"
    # The name and mobile number always go with a request; the birth date only if the
    # person agrees (Part A "How someone joins", step 2).
    share_date_of_birth: bool = False


class JoinResult(BaseModel):
    """'joined' when staff had already added the number, 'open' while the owner decides."""

    status: Literal["joined", "open"]
    gym_name: str
    gym_city: str
    request_id: UUID | None


class ApproveIn(BaseModel):
    plan_id: UUID
    starts_on: date


class Approved(BaseModel):
    member_id: UUID
