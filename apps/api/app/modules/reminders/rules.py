"""Which payment reminders are due (MSG-1, MSG-2). Pure functions."""

from dataclasses import dataclass
from datetime import date, timedelta

CATCH_UP_DAYS = 1  # A reminder missed while the worker was down still goes the next day.


@dataclass(frozen=True)
class Reminder:
    kind: str  # "before", "due" or "overdue"
    offset_days: int  # days before the end date; negative after it


def reminders_due(today: date, ends_on: date, reminder_days: list[int], *, overdue_after: int) -> list[Reminder]:
    """Reminders whose day is today, or yesterday if it was missed. Sending each one
    once is the caller's job (one message per reminder per due date)."""
    planned = [Reminder("due" if days == 0 else "before", days) for days in sorted(set(reminder_days), reverse=True)]
    planned.append(Reminder("overdue", -overdue_after))
    due = []
    for reminder in planned:
        day = ends_on - timedelta(days=reminder.offset_days)
        if day <= today <= day + timedelta(days=CATCH_UP_DAYS):
            due.append(reminder)
    # Only the newest one: if catch-up would send two at once, the older is out of date.
    return due[-1:]
