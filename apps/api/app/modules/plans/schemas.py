from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class PlanOut(BaseModel):
    id: UUID
    name: str
    is_offered: bool
    version_id: UUID
    length_months: int
    price_paise: int | None
    joining_fee_paise: int
    changed_at: datetime
    changed_by_name: str
    can_be_chosen: bool
    sentence: str


class PlanIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    length_months: int = Field(ge=1, le=36)
    price_paise: int | None = Field(default=None, gt=0)
    joining_fee_paise: int = Field(default=0, ge=0)


class OfferIn(BaseModel):
    is_offered: bool


class PlanChange(BaseModel):
    version_id: UUID
    old_price_paise: int | None
    new_price_paise: int | None
    old_length_months: int | None
    new_length_months: int
    joining_fee_paise: int
    changed_by_name: str
    changed_at: datetime
