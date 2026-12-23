"""Training stats (USR-13, Part A "Training stats"). Pure rules: no database, no clock.

Weeks run Monday to Sunday. A workout is one saved log; two in a day count as two.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any


@dataclass(frozen=True)
class Log:
    performed_on: date
    sets: list[dict[str, Any]]


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def planned_in_month(planned_per_week: int, today: date) -> int:
    """Sessions a full month of the schedule holds, rounded to the nearest whole one."""
    days = calendar.monthrange(today.year, today.month)[1]
    return round(planned_per_week * days / 7)


def done_counts(logs: list[Log], today: date) -> tuple[int, int]:
    """Workouts this week and this calendar month."""
    monday = week_start(today)
    week = sum(1 for log in logs if monday <= log.performed_on <= today)
    month = sum(1 for log in logs if (log.performed_on.year, log.performed_on.month) == (today.year, today.month))
    return week, month


def streak_weeks(logs: list[Log], planned_per_week: int, today: date) -> int:
    """Whole weeks in a row, up to now, with at least the planned number of workouts (any
    workout when there is no schedule). This week counts once it is met; until then the
    streak runs to last week, so it never drops to zero on a Monday."""
    target = max(planned_per_week, 1)
    per_week: dict[date, int] = {}
    for log in logs:
        start = week_start(log.performed_on)
        per_week[start] = per_week.get(start, 0) + 1
    week = week_start(today)
    if per_week.get(week, 0) < target:
        week -= timedelta(days=7)
    streak = 0
    while per_week.get(week, 0) >= target:
        streak += 1
        week -= timedelta(days=7)
    return streak


def _top_set(sets: list[dict[str, Any]]) -> dict[str, int]:
    best = max(sets, key=lambda s: ((s.get("weight_g") or 0), (s.get("reps") or 0), (s.get("seconds") or 0)))
    return {key: best.get(key) or 0 for key in ("weight_g", "reps", "seconds")}


def exercise_progress(logs: list[Log]) -> list[dict[str, Any]]:
    """Per exercise: sessions logged, the best set ever and the top set of the latest
    session, so the person sees weight and repetitions going up."""
    by_exercise: dict[str, list[tuple[date, list[dict[str, Any]]]]] = {}
    for log in sorted(logs, key=lambda entry: entry.performed_on):
        grouped: dict[str, list[dict[str, Any]]] = {}
        for entry in log.sets:
            grouped.setdefault(entry["exercise"], []).append(entry)
        for slug, sets in grouped.items():
            by_exercise.setdefault(slug, []).append((log.performed_on, sets))
    progress = []
    for slug, sessions in by_exercise.items():
        tops = [_top_set(sets) for _, sets in sessions]
        best = max(tops, key=lambda t: (t["weight_g"], t["reps"], t["seconds"]))
        progress.append(
            {"exercise": slug, "sessions": len(sessions), "best": best, "latest": tops[-1], "last_on": sessions[-1][0]}
        )
    return sorted(progress, key=lambda p: (-p["sessions"], p["exercise"]))


def muscle_days(logs: list[Log], muscles_of: dict[str, tuple[str, ...]], today: date) -> dict[str, int]:
    """Training days this week for each main muscle group of the exercises done."""
    monday = week_start(today)
    days: dict[str, set[date]] = {}
    for log in logs:
        if not monday <= log.performed_on <= today:
            continue
        for entry in log.sets:
            for muscle in muscles_of.get(entry["exercise"], ()):
                days.setdefault(muscle, set()).add(log.performed_on)
    return {muscle: len(dates) for muscle, dates in sorted(days.items())}
