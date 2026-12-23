"""Sending hours (MSG-4). Pure functions; times are UTC in and out."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


def next_send_time(now: datetime, timezone: str, from_hour: int, until_hour: int) -> datetime:
    """`now` if it is within sending hours in the gym's time zone, otherwise the next
    `from_hour` there. `until_hour` itself is outside: 8 pm means up to 7:59 pm."""
    zone = ZoneInfo(timezone)
    local = now.astimezone(zone)
    if from_hour <= local.hour < until_hour:
        return now
    day = local.date() if local.hour < from_hour else local.date() + timedelta(days=1)
    return datetime.combine(day, time(from_hour), tzinfo=zone).astimezone(now.tzinfo)
