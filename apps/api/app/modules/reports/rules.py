"""The owner's analytics (DSH-4, proposed DSH-6 to DSH-9). Pure functions over plain values."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from app.modules.attendance.service import VisitTime
from app.modules.members.service import PaidPeriod


def month_bounds(month: date) -> tuple[date, date]:
    first = month.replace(day=1)
    return first, (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def months_back(month: date, count: int) -> list[date]:
    """The first days of `count` months ending with `month`'s, oldest first."""
    firsts = [month.replace(day=1)]
    while len(firsts) < count:
        firsts.append((firsts[-1] - timedelta(days=1)).replace(day=1))
    return firsts[::-1]


def percent(part: int, whole: int) -> int | None:
    """Whole percent, half up; None when there is nothing to divide by."""
    return (200 * part + whole) // (2 * whole) if whole else None


def _by_member(periods: Iterable[PaidPeriod]) -> dict[UUID, list[PaidPeriod]]:
    grouped: dict[UUID, list[PaidPeriod]] = defaultdict(list)
    for period in periods:
        grouped[period.member_id].append(period)
    return grouped


def _is_covered(own: list[PaidPeriod], day: date) -> bool:
    return any(p.starts_on <= day <= p.ends_on for p in own)


def renewal_rate(
    periods: list[PaidPeriod], first: date, last: date, today: date, *, grace_days: int
) -> dict[str, int | None]:
    """DSH-4: members whose plan ended in the month (up to today), and how many paid for
    a later period no more than `grace_days` after that end; paying early counts.
    "Waiting" have not paid but are still inside the grace days, so the rate can rise."""
    ended = renewed = waiting = 0
    for own in _by_member(periods).values():
        ending = [p for p in own if first <= p.ends_on <= min(last, today)]
        if not ending:
            continue
        last_end = max(ending, key=lambda p: p.ends_on)
        deadline = last_end.ends_on + timedelta(days=grace_days)
        ended += 1
        if any(p.starts_on > last_end.starts_on and p.paid_on <= deadline for p in own):
            renewed += 1
        elif today <= deadline:
            waiting += 1
    return {"ended": ended, "renewed": renewed, "waiting": waiting, "percent": percent(renewed, ended)}


def retention(periods: list[PaidPeriod], first: date, end: date) -> dict[str, int | None]:
    """Members with a paid period on the month's first day, and how many of them still had
    one on `end` (its last day, or today in the current month)."""
    grouped = _by_member(periods)
    at_start = [own for own in grouped.values() if _is_covered(own, first)]
    kept = sum(1 for own in at_start if _is_covered(own, end))
    return {"at_start": len(at_start), "kept": kept, "percent": percent(kept, len(at_start))}


def members_on(periods: list[PaidPeriod], day: date) -> int:
    """Members with a paid period covering the day."""
    return sum(1 for own in _by_member(periods).values() if _is_covered(own, day))


def new_members(periods: list[PaidPeriod], first: date, end: date) -> int:
    """Members whose first plan was paid for in these days."""
    return len({p.member_id for p in periods if p.source == "new" and first <= p.paid_on <= end})


def month_trend(
    periods: list[PaidPeriod], payments: Sequence[Mapping[str, Any]], firsts: list[date], today: date
) -> list[dict[str, Any]]:
    """Per month: money kept (after voids and refunds), members paid up at its end (today
    for the current month) and new members."""
    trend = []
    for first in firsts:
        last = min(month_bounds(first)[1], today)
        trend.append(
            {
                "month": first,
                "collected_paise": collected(p for p in payments if first <= p["paid_on"] <= last),
                "active_members": members_on(periods, last),
                "new_members": new_members(periods, first, last),
            }
        )
    return trend


def _net(payment: Mapping[str, Any]) -> int:
    return 0 if payment["status"] == "voided" else int(payment["amount_paise"] - payment["refunded_paise"])


def collected(payments: Iterable[Mapping[str, Any]]) -> int:
    return sum(_net(p) for p in payments)


def payers(payments: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Members who paid something they kept, and the amount."""
    kept = [p for p in payments if _net(p) > 0]
    return {"members": len({p["member_id"] for p in kept}), "amount_paise": collected(kept)}


def by_method(payments: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Money kept per payment method, largest first."""
    totals: dict[str, list[int]] = {}
    for payment in payments:
        if _net(payment) > 0:
            total = totals.setdefault(payment["method"], [0, 0])
            total[0] += _net(payment)
            total[1] += 1
    rows = [{"method": m, "amount_paise": t[0], "payments": t[1]} for m, t in totals.items()]
    return sorted(rows, key=lambda r: (-r["amount_paise"], r["method"]))


def visit_summary(times: list[VisitTime]) -> dict[str, Any]:
    """Visits in the month and the time spent. Only checked-out visits have a length;
    the rest are counted, never guessed."""
    known = [t.minutes for t in times if t.minutes is not None]
    visiting = len({t.member_id for t in times})
    return {
        "visits": len(times),
        "visiting_members": visiting,
        "average_visits": round(len(times) / visiting, 1) if visiting else None,
        "timed_visits": len(known),
        "total_minutes": sum(known),
        "average_minutes": round(sum(known) / len(known)) if known else None,
    }


def top_people(times: list[VisitTime], names: Mapping[UUID, str], *, by: str, limit: int) -> list[dict[str, Any]]:
    """The members with the most time ("minutes") or visits ("visits") in the month; ties
    by name. People with no checked-out visit are left out of the time list."""
    per_member: dict[UUID, dict[str, Any]] = {}
    for t in times:
        row = per_member.setdefault(
            t.member_id, {"member_id": t.member_id, "name": names.get(t.member_id, ""), "visits": 0, "total_minutes": 0}
        )
        row["visits"] += 1
        row["total_minutes"] += t.minutes or 0
    key = "total_minutes" if by == "minutes" else "visits"
    rows = [r for r in per_member.values() if r[key] > 0]
    return sorted(rows, key=lambda r: (-r[key], r["name"].lower()))[:limit]
