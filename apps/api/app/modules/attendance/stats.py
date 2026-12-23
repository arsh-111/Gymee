"""Attendance numbers for home screens (DSH-1, DSH-3, DSH-5, APP-3).

Imported by other modules through attendance/service.py only.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.settings import get_settings
from app.modules.attendance import rules
from app.modules.attendance.models import Visit
from app.modules.gyms import service as gyms
from app.modules.members import service as members

PAYING = ("active", "due_soon", "frozen")


def visits_on(session: Session, gym_id: UUID, day: date) -> int:
    """DSH-1 "visits today": counted visits, one per member per visit."""
    return int(
        session.execute(
            select(func.count())
            .select_from(Visit)
            .where(Visit.gym_id == gym_id, Visit.visit_on == day, Visit.cancelled_at.is_(None))
        ).scalar_one()
    )


@dataclass(frozen=True)
class VisitTime:
    member_id: UUID
    visit_on: date
    minutes: int | None


def visit_times(session: Session, gym_id: UUID, first: date, last: date) -> list[VisitTime]:
    """Counted visits between two days with the minutes spent (None without a check-out),
    for the owner's analytics."""
    rows = session.execute(
        select(Visit.member_id, Visit.visit_on, Visit.started_at, Visit.ended_at).where(
            Visit.gym_id == gym_id, Visit.cancelled_at.is_(None), Visit.visit_on.between(first, last)
        )
    )
    return [VisitTime(r.member_id, r.visit_on, rules.visit_minutes(r.started_at, r.ended_at)) for r in rows]


def busy_times(session: Session, gym_id: UUID) -> dict[str, Any]:
    """DSH-3: counted visits over the last BUSY_TIMES_WEEKS weeks by weekday (0 = Monday)
    and hour of arrival, in the gym's own time zone."""
    gym = gyms.get_gym(session, gym_id)
    weeks = get_settings().BUSY_TIMES_WEEKS
    since = clock.now() - timedelta(weeks=weeks)
    counts = [[0] * 24 for _ in range(7)]
    rows = session.execute(
        text(
            "SELECT extract(isodow FROM started_at AT TIME ZONE :tz)::int - 1 AS weekday,"
            " extract(hour FROM started_at AT TIME ZONE :tz)::int AS hour, count(*) AS visits"
            " FROM visits WHERE gym_id = :gym AND cancelled_at IS NULL AND started_at >= :since"
            " GROUP BY 1, 2"
        ),
        {"tz": gym.timezone, "gym": gym_id, "since": since},
    )
    for row in rows:
        counts[row.weekday][row.hour] = row.visits
    return {"weeks": weeks, "counts": counts}


def productivity_summary(
    session: Session, gym_id: UUID, snapshots: list[members.MemberSnapshot], plan_ids: set[UUID] | None
) -> dict[str, Any]:
    """DSH-5: the average productivity rate of paying members, or of those on the given
    plans, with how many are regular, irregular or rarely come. One query for visits."""
    gym = gyms.get_gym(session, gym_id)
    today = clock.today_in(gym.timezone)
    chosen = [
        s
        for s in snapshots
        if s.status in PAYING and s.is_activated and s.starts_on and s.ends_on
        if plan_ids is None or s.plan_id in plan_ids
    ]
    days: dict[UUID, set[date]] = {}
    if chosen:
        first = min(s.starts_on for s in chosen if s.starts_on)
        for member_id, visit_on in session.execute(
            select(Visit.member_id, Visit.visit_on).where(
                Visit.gym_id == gym_id,
                Visit.cancelled_at.is_(None),
                Visit.visit_on >= first,
                Visit.member_id.in_([s.id for s in chosen]),
            )
        ):
            days.setdefault(member_id, set()).add(visit_on)
    opening = _opening(session, gym_id)
    percents: list[int | None] = []
    for s in chosen:
        assert s.starts_on and s.ends_on
        own = {d for d in days.get(s.id, set()) if s.starts_on <= d <= s.ends_on}
        rate = rules.productivity_rate(own, s.starts_on, s.ends_on, today, opening, s.frozen)
        percents.append(rate.percent if rate else None)
    summary = rules.rate_summary(percents, regular=gym.regular_percent, irregular=gym.irregular_percent)
    return {**summary, "members": len(chosen)}


def _opening(session: Session, gym_id: UUID) -> list[rules.OpeningDays]:
    from app.modules.attendance.service import opening_days  # Same module; avoids a cycle.

    return opening_days(session, gym_id)


def own_streaks(visit_days: set[date], today: date, joined_on: date) -> dict[str, Any]:
    """APP-3: current streak in weeks and visits per week."""
    return {
        "streak_weeks": rules.streak_weeks(visit_days, today, min_visits=get_settings().STREAK_WEEK_MIN_VISITS),
        "weekly_average": rules.weekly_average(visit_days, today, since=joined_on),
    }
