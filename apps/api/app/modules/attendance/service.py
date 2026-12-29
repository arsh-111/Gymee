"""Check-ins and visits: location, front desk, undo, corrections, history (ATT, B8).

Coordinates arrive only in `check_in_by_location` and never leave it: they are not
stored, logged, audited or put in an error (ATT-20).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.ids import new_id
from app.core.settings import get_settings
from app.modules.attendance import rules
from app.modules.attendance.models import Scan, Visit
from app.modules.attendance.stats import own_streaks
from app.modules.audit import service as audit
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.members import service as members

Method = Literal["location", "qr", "rfid", "manual"]
LocationResult = Literal["checked_in", "already_checked_in", "undone", "too_far", "not_accurate", "closed", "off"]


@dataclass(frozen=True)
class ScanIn:
    member_id: UUID
    method: Method
    scanned_at: datetime
    client_key: str
    recorded_by: UUID | None = None
    recorded_by_name: str | None = None
    device_id: UUID | None = None
    credential_id: UUID | None = None


@dataclass(frozen=True)
class ScanOutcome:
    visit: Visit | None
    is_new_visit: bool
    is_duplicate: bool


def _local(moment: datetime, timezone: str) -> datetime:
    return moment.astimezone(ZoneInfo(timezone))


def _counts(visit: Visit) -> bool:
    return visit.cancelled_at is None


def _matching_visit(session: Session, scan: ScanIn, window: timedelta) -> Visit | None:
    """ATT-3: the visit this scan belongs to. A scan up to `window` after a visit's start
    joins it; an earlier scan that arrives late (offline device) joins a visit starting
    within `window` after it, and moves its start earlier. Counted visits win over
    cancelled ones."""
    nearby = session.scalars(
        select(Visit)
        .where(
            Visit.member_id == scan.member_id,
            Visit.started_at > scan.scanned_at - window,
            Visit.started_at < scan.scanned_at + window,
        )
        .order_by(Visit.cancelled_at.is_not(None), Visit.started_at)
    ).all()
    return nearby[0] if nearby else None


def record_scan(session: Session, gym_id: UUID, scan: ScanIn) -> ScanOutcome:
    """Save one scan and fold it into a visit (ATT-3, ATT-9, ATT-11).

    Promises: the same `client_key` twice changes nothing; scans within
    VISIT_MERGE_HOURS of a visit's start are one visit; the visit keeps the member's
    status at the time, so an expired member's visit is marked expired.
    Changes: scans, visits, the member's last visit day; a member marked as left
    becomes Expired again (lifecycle). Raises not_found for another gym's member and
    409 member_removed for a removed member.
    """
    existing = session.scalars(select(Scan).where(Scan.gym_id == gym_id, Scan.client_key == scan.client_key)).first()
    if existing is not None:
        visit = session.get(Visit, existing.visit_id) if existing.visit_id else None
        return ScanOutcome(visit, is_new_visit=False, is_duplicate=True)
    # Lock the member row: two devices uploading the same member's scans must not both
    # start a visit (B8). Scans cannot be locked; they are append-only.
    member = members.lock_member(session, gym_id, scan.member_id)
    if member.is_removed:
        raise conflict("member_removed", "This member was removed.")
    window = timedelta(hours=get_settings().VISIT_MERGE_HOURS)
    timezone = gyms.get_gym(session, gym_id).timezone
    visit = _matching_visit(session, scan, window)
    is_new = False
    if visit is not None and not _counts(visit) and scan.method != "location":
        # Staff or the entrance saw the member, so a visit the member undid is not a reason
        # to ignore them. Location check-ins after an undo stay ignored (ATT-18).
        visit = None
    if visit is None:
        status = members.refresh_status(session, gym_id, scan.member_id)
        visit = Visit(
            id=new_id(),
            gym_id=gym_id,
            member_id=scan.member_id,
            started_at=scan.scanned_at,
            visit_on=_local(scan.scanned_at, timezone).date(),
            method=scan.method,
            member_status=status,
            recorded_by=scan.recorded_by,
            recorded_by_name=scan.recorded_by_name,
            created_at=clock.now(),
        )
        session.add(visit)
        session.flush()
        is_new = True
    elif scan.scanned_at < visit.started_at:
        # A late-arriving earlier scan: the old start becomes a sign of still being there.
        previous_start = visit.started_at
        visit.started_at = scan.scanned_at
        visit.visit_on = _local(scan.scanned_at, timezone).date()
        if _counts(visit):
            _note_still_there(visit, previous_start)
    elif _counts(visit):
        _note_still_there(visit, scan.scanned_at)
    session.add(
        Scan(
            id=new_id(),
            gym_id=gym_id,
            member_id=scan.member_id,
            method=scan.method,
            scanned_at=scan.scanned_at,
            client_key=scan.client_key,
            device_id=scan.device_id,
            credential_id=scan.credential_id,
            recorded_by=scan.recorded_by,
            recorded_by_name=scan.recorded_by_name,
            visit_id=visit.id,
            created_at=clock.now(),
        )
    )
    if _counts(visit):
        members.clear_left(session, gym_id, scan.member_id)
        members.record_visit_day(session, gym_id, scan.member_id, visit.visit_on)
        members.refresh_status(session, gym_id, scan.member_id)
    return ScanOutcome(visit, is_new_visit=is_new, is_duplicate=False)


def _note_still_there(visit: Visit, seen_at: datetime) -> None:
    """Proposed ATT-21: scanning again at the entrance is how a member checks out."""
    min_gap = timedelta(minutes=get_settings().CHECKOUT_MIN_MINUTES)
    new_end = rules.later_end(visit.started_at, visit.ended_at, seen_at, min_gap=min_gap)
    if new_end is not None:
        visit.ended_at, visit.end_method, visit.ended_by_name = new_end, "scan", None


def _check_out(visit: Visit, *, method: Literal["member", "staff"], by_name: str) -> Visit:
    """End a counted visit now. Only within VISIT_MERGE_HOURS of its start: after that a
    check-out would invent hours nobody saw. Raises 409 visit_not_open."""
    now = clock.now()
    window = timedelta(hours=get_settings().VISIT_MERGE_HOURS)
    if visit.cancelled_at is not None or now - visit.started_at > window or now < visit.started_at:
        raise conflict("visit_not_open", "This visit can no longer be checked out.")
    visit.ended_at, visit.end_method, visit.ended_by_name = now, method, by_name
    return visit


def check_out_own(session: Session, *, gym_id: UUID, user_id: UUID, visit_id: UUID) -> Visit:
    """Proposed ATT-22: the member taps "Check out" when leaving. Doing it again moves the
    end to now. Raises not_found for someone else's visit and 409 visit_not_open."""
    visit = _get_visit(session, gym_id, visit_id, lock=True)
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None or member.id != visit.member_id:
        raise not_found("visit")
    return _check_out(visit, method="member", by_name=member.name)


def check_out_by_staff(session: Session, *, gym_id: UUID, member_id: UUID, actor_name: str) -> Visit:
    """Proposed ATT-22: the front desk checks a member out: the visit still open from the
    last VISIT_MERGE_HOURS. Raises not_found for another gym's member and 409
    visit_not_open when there is none."""
    members.get_member(session, gym_id, member_id)
    since = clock.now() - timedelta(hours=get_settings().VISIT_MERGE_HOURS)
    visit = session.scalars(
        select(Visit)
        .where(Visit.member_id == member_id, Visit.cancelled_at.is_(None), Visit.started_at >= since)
        .order_by(Visit.started_at.desc())
        .limit(1)
        .with_for_update()
    ).first()
    if visit is None:
        raise conflict("visit_not_open", "This member has no visit to check out.")
    return _check_out(visit, method="staff", by_name=actor_name)


def _is_adult(session: Session, gym_id: UUID, user_id: UUID, today: date) -> bool:
    """B11: location check-in stays off for under-18s, and for anyone whose age is unknown."""
    birth = members.adult_birth_date(session, gym_id, user_id) or identity.get_user(session, user_id).date_of_birth
    return birth is not None and not identity.is_minor(birth, today)


def check_in_by_location(
    session: Session,
    *,
    gym_id: UUID,
    user_id: UUID,
    latitude: float,
    longitude: float,
    accuracy_m: float,
    client_key: str,
) -> tuple[LocationResult, Visit | None]:
    """ATT-15, ATT-17, ATT-19: the server decides whether the member is inside, in B8's order.
    The coordinates are used for one check and then dropped (ATT-20)."""
    gym = gyms.get_gym(session, gym_id)
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None:
        raise not_found("member")
    now = clock.now()
    local_now = _local(now, gym.timezone)
    if (
        not _is_adult(session, gym_id, user_id, local_now.date())
        or "location" not in identity.active_consents(session, user_id)
        or not gym.is_location_checkin_on
        or gym.latitude is None
        or gym.longitude is None
    ):
        return "off", None
    if not rules.is_open_at(local_now.replace(tzinfo=None), opening_days(session, gym_id)):
        return "closed", None
    if accuracy_m > get_settings().LOCATION_MAX_ACCURACY_M:
        return "not_accurate", None
    if not rules.is_within_reach(
        latitude,
        longitude,
        centre=(gym.latitude, gym.longitude),
        outline=gym.location_outline,
        reach_m=gym.checkin_radius_m,
    ):
        return "too_far", None
    outcome = record_scan(
        session,
        gym_id,
        ScanIn(member_id=member.id, method="location", scanned_at=now, client_key=client_key, recorded_by=user_id),
    )
    visit = outcome.visit
    if visit is None or not _counts(visit):
        return "undone", None
    return ("checked_in" if outcome.is_new_visit else "already_checked_in"), visit


def opening_days(session: Session, gym_id: UUID) -> list[rules.OpeningDays]:
    """Opening days over time. A gym registered before this history was kept has none,
    so its current settings stand for all of its past."""
    history = [
        rules.OpeningDays(r.effective_from, r.closed_weekdays, r.opens_at, r.closes_at)
        for r in gyms.opening_rules(session, gym_id)
    ]
    if history:
        return history
    gym = gyms.get_gym(session, gym_id)
    return [rules.OpeningDays(date.min, tuple(gym.closed_weekdays), gym.opens_at, gym.closes_at)]


def check_in_by_staff(
    session: Session, *, gym_id: UUID, member_id: UUID, actor_id: UUID, actor_name: str, client_key: str
) -> ScanOutcome:
    """ATT-4: staff check a member in by name; the visit shows who did it. Allowed for
    expired and inactive members (ATT-9, lifecycle)."""
    return record_scan(
        session,
        gym_id,
        ScanIn(
            member_id=member_id,
            method="manual",
            scanned_at=clock.now(),
            client_key=client_key,
            recorded_by=actor_id,
            recorded_by_name=actor_name,
        ),
    )


def _get_visit(session: Session, gym_id: UUID, visit_id: UUID, *, lock: bool = False) -> Visit:
    visit = session.get(Visit, visit_id, with_for_update=lock)
    if visit is None or visit.gym_id != gym_id:
        raise not_found("visit")
    return visit


def undo_location_visit(session: Session, *, gym_id: UUID, user_id: UUID, visit_id: UUID) -> Visit:
    """ATT-18: the member undoes their own location check-in on the same day. Doing it
    twice changes nothing. Raises not_found for someone else's visit and 409
    cannot_undo for another method or another day."""
    visit = _get_visit(session, gym_id, visit_id, lock=True)
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None or member.id != visit.member_id:
        raise not_found("visit")
    if visit.cancel_kind == "undone":
        return visit
    today = clock.today_in(gyms.get_gym(session, gym_id).timezone)
    if visit.method != "location" or visit.visit_on != today or visit.cancelled_at is not None:
        raise conflict("cannot_undo", "Only today's location check-in can be undone.")
    visit.cancelled_at, visit.cancel_kind, visit.cancelled_by_name = clock.now(), "undone", member.name
    _refresh_last_visit(session, gym_id, visit.member_id)
    return visit


def correct_visit(
    session: Session,
    *,
    gym_id: UUID,
    actor_id: UUID,
    actor_name: str,
    visit_id: UUID,
    action: Literal["remove", "move"],
    reason: str,
    started_at: datetime | None,
) -> Visit:
    """ATT-6: the owner removes a visit or moves its time, with a reason. The scans and
    the original start time are kept, and the change is audited (NFR-8)."""
    reason = reason.strip()
    if not reason:
        raise AppError("reason_required", "Say why this visit is being corrected.", 422, "reason")
    visit = _get_visit(session, gym_id, visit_id, lock=True)
    before = _audit_view(visit)
    now = clock.now()
    if action == "remove":
        if visit.cancelled_at is None:
            visit.cancelled_at, visit.cancel_kind = now, "removed"
            visit.cancel_reason, visit.cancelled_by_name = reason, actor_name
    else:
        if started_at is None or started_at > now:
            raise AppError("invalid_visit_time", "Choose a time that has passed.", 422, "started_at")
        # Read before changing the visit: the query would flush a half-made change.
        visit_on = _local(started_at, gyms.get_gym(session, gym_id).timezone).date()
        if visit.ended_at is not None and visit.ended_at < started_at:
            # The new start is after the recorded end, so that end no longer means anything.
            visit.ended_at, visit.end_method, visit.ended_by_name = None, None, None
        visit.original_started_at = visit.original_started_at or visit.started_at
        visit.started_at, visit.visit_on = started_at, visit_on
    visit.corrected_at, visit.correction_reason, visit.corrected_by_name = now, reason, actor_name
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action=f"visit.{action}d" if action == "remove" else "visit.moved",
        entity="visit",
        entity_id=visit.id,
        before=before,
        after=_audit_view(visit),
        reason=reason,
    )
    _refresh_last_visit(session, gym_id, visit.member_id)
    return visit


def _audit_view(visit: Visit) -> dict[str, Any]:
    return {"started_at": visit.started_at.isoformat(), "is_counted": _counts(visit)}


def _refresh_last_visit(session: Session, gym_id: UUID, member_id: UUID) -> None:
    session.flush()
    last = session.scalars(
        select(Visit.visit_on)
        .where(Visit.member_id == member_id, Visit.cancelled_at.is_(None))
        .order_by(Visit.visit_on.desc())
        .limit(1)
    ).first()
    members.set_last_visit_day(session, gym_id, member_id, last)
    members.refresh_status(session, gym_id, member_id)


# --- History --------------------------------------------------------------------


def describe_visit(visit: Visit) -> dict[str, Any]:
    return {
        "id": visit.id,
        "started_at": visit.started_at,
        "visit_on": visit.visit_on,
        "method": visit.method,
        "member_status": visit.member_status,
        "recorded_by_name": visit.recorded_by_name,
        "is_counted": _counts(visit),
        "cancel_kind": visit.cancel_kind,
        "cancel_reason": visit.cancel_reason,
        "original_started_at": visit.original_started_at,
        "correction_reason": visit.correction_reason,
        "ended_at": visit.ended_at,
        "end_method": visit.end_method,
        "minutes": rules.visit_minutes(visit.started_at, visit.ended_at),
    }


@identity.privacy.exports("visits")
def _export_visits(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    """USR-15: every visit to every gym, cancelled ones marked."""
    kept = ("visit_on", "started_at", "ended_at", "method", "is_counted", "cancel_reason", "correction_reason")
    visits = []
    for member in members.own_records(session, user_id):
        gym = gyms.get_gym(session, member.gym_id).name
        rows = session.scalars(select(Visit).where(Visit.member_id == member.id).order_by(Visit.started_at))
        visits += [{"gym": gym, **{k: v for k, v in describe_visit(row).items() if k in kept}} for row in rows]
    return visits


def visit_days(session: Session, member_id: UUID, first: date, last: date) -> set[date]:
    return set(
        session.scalars(
            select(Visit.visit_on).where(
                Visit.member_id == member_id,
                Visit.cancelled_at.is_(None),
                Visit.visit_on.between(first, last),
            )
        )
    )


def productivity(session: Session, gym_id: UUID, member_id: UUID) -> dict[str, Any]:
    """B9 for the current period: percent (None = too early to say) and its group."""
    gym = gyms.get_gym(session, gym_id)
    period = members.rate_period(session, member_id)
    if period is None:
        return {"percent": None, "visited_days": 0, "open_days": 0, "group": None}
    today = clock.today_in(gym.timezone)
    rate = rules.productivity_rate(
        visit_days(session, member_id, period.starts_on, period.ends_on),
        period.starts_on,
        period.ends_on,
        today,
        opening_days(session, gym_id),
        period.frozen,
    )
    if rate is None:
        return {"percent": None, "visited_days": 0, "open_days": 0, "group": None}
    group = rules.classify(rate.percent, regular=gym.regular_percent, irregular=gym.irregular_percent)
    return {"percent": rate.percent, "visited_days": rate.visited_days, "open_days": rate.open_days, "group": group}


def member_visits(session: Session, gym_id: UUID, member_id: UUID, limit: int = 60) -> dict[str, Any]:
    """Staff view: recent visits, cancelled ones included and marked, plus the rate."""
    members.get_member(session, gym_id, member_id)
    rows = session.scalars(
        select(Visit).where(Visit.member_id == member_id).order_by(Visit.started_at.desc()).limit(limit)
    )
    return {"visits": [describe_visit(v) for v in rows], "productivity": productivity(session, gym_id, member_id)}


def own_visits(session: Session, gym_id: UUID, user_id: UUID, month: date) -> dict[str, Any]:
    """APP-1 and the member's own rate: days visited in one month, and today's visit."""
    member = members.find_member_for_user(session, gym_id, user_id)
    if member is None:
        raise not_found("member")
    first = month.replace(day=1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    today = clock.today_in(gyms.get_gym(session, gym_id).timezone)
    # Streaks look back past this month: up to five weeks before it.
    recent = visit_days(session, member.id, min(first, today) - timedelta(weeks=5), today)
    todays = session.scalars(
        select(Visit).where(Visit.member_id == member.id, Visit.visit_on == today).order_by(Visit.started_at.desc())
    ).first()
    month_visits = session.scalars(
        select(Visit)
        .where(Visit.member_id == member.id, Visit.cancelled_at.is_(None), Visit.visit_on.between(first, last))
        .order_by(Visit.started_at.desc())
    ).all()
    return {
        "month": first,
        "visit_days": sorted(visit_days(session, member.id, first, last)),
        "today": describe_visit(todays) if todays else None,
        "productivity": productivity(session, gym_id, member.id),
        "visits_this_month": len(visit_days(session, member.id, first, last)),
        **own_streaks(recent, today, member.joined_on),
        "time": rules.time_summary([rules.visit_minutes(v.started_at, v.ended_at) for v in month_visits]),
        "visits": [describe_visit(v) for v in month_visits],
    }


# Re-exported: other modules import only service.py.
from app.modules.attendance.stats import VisitTime as VisitTime  # noqa: E402
from app.modules.attendance.stats import busy_times as busy_times  # noqa: E402
from app.modules.attendance.stats import productivity_summary as productivity_summary  # noqa: E402
from app.modules.attendance.stats import visit_times as visit_times  # noqa: E402
from app.modules.attendance.stats import visits_on as visits_on  # noqa: E402
