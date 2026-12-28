from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CodeRequest(BaseModel):
    mobile: str = Field(max_length=20)
    purpose: Literal["login", "signup", "password_reset"] = "login"


class CodeSent(BaseModel):
    sent: bool = True
    expires_in_seconds: int = 300


class CodeLogin(BaseModel):
    mobile: str = Field(max_length=20)
    code: str = Field(min_length=4, max_length=8)


class PasswordLogin(BaseModel):
    mobile: str = Field(max_length=20)
    password: str = Field(min_length=1, max_length=200)


class SignUp(BaseModel):
    mobile: str = Field(max_length=20)
    code: str = Field(min_length=4, max_length=8)
    name: str = Field(min_length=1, max_length=120)
    date_of_birth: date
    accepted_notice: bool
    parent_name: str | None = Field(default=None, max_length=120)
    allow_promotions: bool = False


class PasswordReset(BaseModel):
    mobile: str = Field(max_length=20)
    code: str = Field(min_length=4, max_length=8)
    new_password: str = Field(min_length=1, max_length=200)


class LoginResult(BaseModel):
    signed_in: bool
    second_factor_required: bool = False


class GymMembership(BaseModel):
    gym_id: UUID
    name: str
    code: str
    city: str
    status: str
    roles: list[str]
    # Release 2 switches at this gym (B12).
    features: dict[str, bool]


class Me(BaseModel):
    user_id: UUID
    name: str
    mobile: str
    date_of_birth: date | None
    email: str | None
    # AUTH-7: a Google account signs in to this account.
    has_google: bool
    is_platform_admin: bool
    is_exercise_reviewer: bool
    consents: list[str]
    gyms: list[GymMembership]


class DeleteAccount(BaseModel):
    code: str = Field(min_length=4, max_length=8)


class ConsentIn(BaseModel):
    is_given: bool


class PushToken(BaseModel):
    # Google gives no fixed length; today's are under 200 characters.
    token: str | None = Field(min_length=1, max_length=1000)


class GoogleStatus(BaseModel):
    """AUTH-7: whether "Continue with Google" is offered, and the Google account waiting
    for the person to confirm their number, if any."""

    is_available: bool
    is_waiting: bool = False
    pending_email: str | None = None
    pending_name: str | None = None
