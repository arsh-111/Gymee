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


# --- Owner analytics (DSH-4, proposed DSH-6 to DSH-9) ------------------------------


class CountAmount(BaseModel):
    members: int
    amount_paise: int


class RenewalRate(BaseModel):
    ended: int
    renewed: int
    waiting: int
    percent: int | None


class Retention(BaseModel):
    at_start: int
    kept: int
    percent: int | None


class StatusCount(BaseModel):
    status: str
    members: int


class MonthTrend(BaseModel):
    month: date
    collected_paise: int
    active_members: int
    new_members: int


class MethodTotal(BaseModel):
    method: str
    amount_paise: int
    payments: int


class VisitSummary(BaseModel):
    visits: int
    visiting_members: int
    average_visits: float | None
    timed_visits: int
    total_minutes: int
    average_minutes: int | None


class PersonTime(BaseModel):
    member_id: UUID
    name: str
    visits: int
    total_minutes: int


class PlanCount(BaseModel):
    plan_id: UUID
    name: str
    members: int


class Analytics(BaseModel):
    month: date
    # The last day counted: today in the current month.
    through: date
    renewal_grace_days: int
    due_soon_days: int
    # As of today, whichever month is chosen.
    statuses: list[StatusCount]
    paying_members: int
    part_paid: CountAmount
    due: CountAmount
    overdue: CountAmount
    plans: list[PlanCount]
    # The chosen month.
    new_members: int
    renewal: RenewalRate
    retention: Retention
    paid: CountAmount
    average_paid_paise: int | None
    methods: list[MethodTotal]
    visits: VisitSummary
    top_by_time: list[PersonTime]
    top_by_visits: list[PersonTime]
    # The last ANALYTICS_REVENUE_MONTHS months, oldest first, ending with the chosen one.
    months: list[MonthTrend]
