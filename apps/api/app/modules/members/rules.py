"""Membership dates and status (B9, "Membership lifecycle"). Pure functions only."""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

STATUSES = ("pending_payment", "active", "due_soon", "frozen", "expired", "inactive", "removed")


@dataclass(frozen=True)
class Period:
    starts_on: date
    ends_on: date
    is_activated: bool


@dataclass(frozen=True)
class StatusFacts:
    period: Period | None
    freezes: tuple[tuple[date, date], ...]
    is_removed: bool
    left_on: date | None
    last_visit_on: date | None


def add_months(day: date, months: int) -> date:
    """Keep the day of the month, or use the month's last day when it does not exist:
    31 August plus 6 months is the last day of February."""
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def period_end(starts_on: date, months: int) -> date:
    """A paid period includes its first day and ends the day before the next would start:
    3 months from 23 December ends on 22 March."""
    return add_months(starts_on, months) - timedelta(days=1)


def renewal_start(today: date, current_end: date, visited_after_expiry: bool) -> date:
    """B1 and B9. Paying early, or late after training on, continues from the old end
    date, so those days are paid for. Late without visits starts from the payment date."""
    if today <= current_end or visited_after_expiry:
        return current_end + timedelta(days=1)
    return today


def freeze_end(ends_on: date, days: int) -> date:
    """MEM-7: freezing for N days moves the end date by N days."""
    return ends_on + timedelta(days=days)


def membership_status(facts: StatusFacts, today: date, *, due_soon_days: int, inactive_after_days: int) -> str:
    """Status from dates, payments, freezes and visits; nobody sets it by hand (MEM-10, MEM-11)."""
    if facts.is_removed:
        return "removed"
    # MEM-11, USR-8: someone who has left is Inactive, even with paid days left. Paying
    # again or a check-in by staff clears the leaving date.
    if facts.left_on is not None and facts.left_on <= today:
        return "inactive"
    period = facts.period
    if period is None or not period.is_activated:
        return "pending_payment"
    if any(start <= today <= end for start, end in facts.freezes):
        return "frozen"
    if today <= period.ends_on:
        return "due_soon" if (period.ends_on - today).days <= due_soon_days else "active"
    # Expired: the plan ended but they may still be training (ATT-9).
    last_activity = max(period.ends_on, facts.last_visit_on or period.ends_on)
    if (today - last_activity).days >= inactive_after_days:
        return "inactive"
    return "expired"
