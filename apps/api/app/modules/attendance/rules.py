"""Distance, opening hours and the productivity rate (ATT-17, B8, B9). Pure functions."""

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.core import geo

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


def is_within_reach(
    latitude: float,
    longitude: float,
    *,
    centre: tuple[float, float],
    outline: list[list[float]] | None,
    reach_m: float,
) -> bool:
    """ATT-15, ATT-19: inside the gym's outline or within reach_m of its edge; without an
    outline, within reach_m of its single position."""
    here = (latitude, longitude)
    if outline:
        corners = [(c[0], c[1]) for c in outline]
        return geo.is_inside(here, corners) or geo.distance_to_edge_m(here, corners) <= reach_m
    return distance_m(latitude, longitude, centre[0], centre[1]) <= reach_m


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


def week_start(day: date) -> date:
    """Weeks run Monday to Sunday."""
    return day - timedelta(days=day.weekday())


def streak_weeks(visit_days: set[date], today: date, *, min_visits: int) -> int:
    """APP-3, B9: weeks in a row with at least `min_visits` visits, so rest days do not
    break it. The current week counts once it reaches the number and never breaks the
    streak before then."""
    per_week: dict[date, int] = {}
    for day in visit_days:
        per_week[week_start(day)] = per_week.get(week_start(day), 0) + 1
    current = week_start(today)
    streak = 1 if per_week.get(current, 0) >= min_visits else 0
    week = current - timedelta(weeks=1)
    while per_week.get(week, 0) >= min_visits:
        streak += 1
        week -= timedelta(weeks=1)
    return streak


def weekly_average(visit_days: set[date], today: date, *, since: date, weeks: int = 4) -> float | None:
    """APP-3 "visits per week": the average over the last `weeks` full weeks, counting
    only full weeks that start on or after `since` (joining). None before a full week."""
    current = week_start(today)
    starts = [current - timedelta(weeks=n) for n in range(1, weeks + 1)]
    starts = [s for s in starts if s >= since]
    if not starts:
        return None
    first = min(starts)
    visits = sum(1 for day in visit_days if first <= day < current)
    return round(visits / len(starts), 1)


def rate_summary(percents: list[int | None], *, regular: int, irregular: int) -> dict[str, int | None]:
    """DSH-5: the average rate and how many members are in each group. Members whose
    rate is too early to say are counted apart and left out of the average."""
    known = [p for p in percents if p is not None]
    groups = {"regular": 0, "irregular": 0, "rarely": 0}
    for percent in known:
        groups[classify(percent, regular=regular, irregular=irregular)] += 1
    # Half up in whole numbers, like the member's own rate.
    average = (2 * sum(known) + len(known)) // (2 * len(known)) if known else None
    return {"average_percent": average, **groups, "too_early": len(percents) - len(known)}


# --- Time in the gym (proposed ATT-21, ATT-22) ----------------------------------------


def later_end(
    started_at: datetime, ended_at: datetime | None, seen_at: datetime, *, min_gap: timedelta
) -> datetime | None:
    """A sign the member was still there at `seen_at` (a later scan): the new end of the
    visit, or None when it changes nothing. Too soon after arriving is a double scan at
    the door, not a visit of a few seconds; an earlier sign never shortens a visit."""
    if seen_at - started_at < min_gap:
        return None
    if ended_at is not None and seen_at <= ended_at:
        return None
    return seen_at


def visit_minutes(started_at: datetime, ended_at: datetime | None) -> int | None:
    """Whole minutes spent, rounded down; None when the member never checked out."""
    if ended_at is None:
        return None
    return int((ended_at - started_at).total_seconds() // 60)


def time_summary(minutes: list[int | None]) -> dict[str, int | None]:
    """Total and average time over visits whose length is known, and how many visits
    that is. Visits without a check-out are counted apart, never guessed."""
    known = [m for m in minutes if m is not None]
    return {
        "total_minutes": sum(known),
        "timed_visits": len(known),
        "untimed_visits": len(minutes) - len(known),
        "average_minutes": round(sum(known) / len(known)) if known else None,
    }


@dataclass(frozen=True)
class DeviceHealth:
    """What the server knows about an entrance device from its last sync."""

    last_heard_at: datetime  # the last sync, or when it was added if it never synced
    pending_scans: int
    clock_offset_ms: int | None


def device_problems(
    device: DeviceHealth,
    now: datetime,
    *,
    is_open: bool,
    silent_after: timedelta,
    waiting_after: timedelta,
    clock_limit_ms: int,
) -> list[str]:
    """NFR-9 and Part A "Watch it": what the team should hear about one device. Silence
    counts only while the gym is open: a device switched off at night is normal."""
    quiet_for = now - device.last_heard_at
    problems = []
    if is_open and quiet_for > silent_after:
        problems.append("silent")
    if device.pending_scans > 0 and quiet_for > waiting_after:
        problems.append("scans_waiting")
    if device.clock_offset_ms is not None and abs(device.clock_offset_ms) > clock_limit_ms:
        problems.append("clock_wrong")
    return problems
