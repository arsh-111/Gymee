"""Distance, opening hours and the productivity rate (ATT-17, B8, B9). Pure functions."""

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

EARTH_RADIUS_M = 6_371_000


@dataclass(frozen=True)
class OpeningDays:
    """The gym's opening days and hours from `effective_from` until the next change."""

    effective_from: date
    closed_weekdays: tuple[int, ...]  # 0 = Monday ... 6 = Sunday
    opens_at: time
    closes_at: time


@dataclass(frozen=True)
class Rate:
    visited_days: int
    open_days: int
    percent: int


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres (haversine): exact enough for a 50-300 m circle."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def _rule_on(day: date, rules: list[OpeningDays]) -> OpeningDays:
    # Days before the first recorded rule use the first one: nothing older is known.
    current = rules[0]
    for rule in rules:
        if rule.effective_from <= day:
            current = rule
    return current


def is_open_day(day: date, rules: list[OpeningDays]) -> bool:
    return day.weekday() not in _rule_on(day, rules).closed_weekdays


def is_open_at(local: datetime, rules: list[OpeningDays]) -> bool:
    """Open day and between opening and closing time, in the gym's own time zone."""
    rule = _rule_on(local.date(), rules)
    return is_open_day(local.date(), rules) and rule.opens_at <= local.time() < rule.closes_at


def productivity_rate(
    visit_days: set[date],
    starts_on: date,
    ends_on: date,
    today: date,
    rules: list[OpeningDays],
    frozen: list[tuple[date, date]],
) -> Rate | None:
    """B9: days visited ÷ days the gym was open so far in the period, leaving out frozen
    days. Today counts only once the member has visited, so the rate does not dip each
    morning. None means too early to say: no open day has passed yet."""
    last = min(ends_on, today if today in visit_days else today - timedelta(days=1))
    open_days = visited = 0
    day = starts_on
    while day <= last:
        is_frozen = any(start <= day <= end for start, end in frozen)
        if not is_frozen and is_open_day(day, rules):
            open_days += 1
            visited += day in visit_days
        day += timedelta(days=1)
    if open_days == 0:
        return None
    return Rate(visited, open_days, (200 * visited + open_days) // (2 * open_days))


def classify(percent: int, *, regular: int, irregular: int) -> str:
    """DSH-5 groups; the owner sets both limits."""
    if percent >= regular:
        return "regular"
    return "irregular" if percent >= irregular else "rarely"
