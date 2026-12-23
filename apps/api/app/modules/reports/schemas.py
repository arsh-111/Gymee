from datetime import date
from uuid import UUID

from pydantic import BaseModel


class NotVisited(BaseModel):
    id: UUID
    name: str
    mobile: str
    last_visit_on: date | None
    status: str


class RateSummary(BaseModel):
    members: int
    average_percent: int | None
    regular: int
    irregular: int
    rarely: int
    too_early: int


class Dashboard(BaseModel):
    today: date
    active_members: int
    due_soon_days: int
    due_members: int
    overdue_members: int
    visits_today: int
    collected_today_paise: int
    not_visited_days: int
    not_visited_count: int
    not_visited: list[NotVisited]
    # Owner only (revenue and reports); None for the front desk.
    collected_this_month_paise: int | None
    due_amount_paise: int | None
    overdue_paise: int | None
    productivity: RateSummary | None
    plan_lengths: list[int]


class BusyTimes(BaseModel):
    weeks: int
    # counts[weekday][hour]: weekday 0 = Monday, hour 0-23 in the gym's time zone.
    counts: list[list[int]]
