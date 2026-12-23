from datetime import datetime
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


class SuspendRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class GymStatus(BaseModel):
    gym_id: UUID
    status: str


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
