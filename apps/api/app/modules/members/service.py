"""Members, their membership periods and status, and joining and leaving a gym
(MEM-1, MEM-5 to MEM-11, USR-2 to USR-4, USR-8).

Other modules import only this file from members.
"""

import base64
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.db import acting_in_gym
from app.core.errors import AppError, conflict, forbidden, not_found
from app.core.ids import new_id
from app.core.mobile import normalise_mobile
from app.core.settings import get_settings
from app.integrations.storage import get_storage
from app.integrations.storage.images import clean_photo
from app.modules.audit import service as audit
from app.modules.gyms import service as gyms
from app.modules.gyms.events import InvitationAccepted, on_invitation_accepted
from app.modules.identity import service as identity
from app.modules.members import rules
from app.modules.members.models import Freeze, Member, Membership
from app.modules.plans import service as plans

# Calendar months for other modules' periods (TRN-8), the same rule as memberships.
add_months = rules.add_months

DEFAULT_PAGE, MAX_PAGE = 50, 100
LIST_FILTERS = (*rules.STATUSES, "not_visited")


@dataclass(frozen=True)
class GymFacts:
    """The settings status rules need, read once per request."""

    timezone: str
    due_soon_days: int
    inactive_after_days: int

    @property
    def today(self) -> date:
        return clock.today_in(self.timezone)


def gym_facts(session: Session, gym_id: UUID) -> GymFacts:
    gym = gyms.get_gym(session, gym_id)
    return GymFacts(gym.timezone, max(gym.reminder_days or [7]), gym.inactive_after_days)


# --- Reading --------------------------------------------------------------------


def get_member(session: Session, gym_id: UUID, member_id: UUID, *, lock: bool = False) -> Member:
    member = session.get(Member, member_id, with_for_update=lock)
    if member is None or member.gym_id != gym_id:
        raise not_found("member")
    return member


def current_period(session: Session, member_id: UUID) -> Membership | None:
    return session.scalars(select(Membership).where(Membership.member_id == member_id, Membership.is_current)).first()


def periods(session: Session, member_id: UUID) -> list[Membership]:
    return list(
        session.scalars(
            select(Membership).where(Membership.member_id == member_id).order_by(Membership.starts_on.desc())
        )
    )


def freezes_for(session: Session, member_id: UUID) -> list[Freeze]:
    return list(session.scalars(select(Freeze).where(Freeze.member_id == member_id).order_by(Freeze.starts_on)))


def _status_facts(
    period: rules.Period | None,
    freezes: tuple[tuple[date, date], ...],
    *,
    is_removed: bool,
    left_at: datetime | None,
    last_visit_on: date | None,
) -> rules.StatusFacts:
    left_on = left_at.astimezone(clock.now().tzinfo).date() if left_at else None
    return rules.StatusFacts(
        period=period, freezes=freezes, is_removed=is_removed, left_on=left_on, last_visit_on=last_visit_on
    )


def _facts(member: Member, period: Membership | None, freezes: list[Freeze], timezone: str) -> rules.StatusFacts:
    current = [(f.starts_on, f.ends_on) for f in freezes if period and f.membership_id == period.id]
    return _status_facts(
        rules.Period(period.starts_on, period.ends_on, period.is_activated) if period else None,
        tuple(current),
        is_removed=member.is_removed,
        left_at=member.left_at,
        last_visit_on=member.last_visit_on,
    )


def status_of(session: Session, member: Member, facts: GymFacts) -> str:
    """Worked out from dates now, so a read never shows a status older than its dates (B9)."""
    return _status_from(member, current_period(session, member.id), freezes_for(session, member.id), facts)


def _status_from(member: Member, period: Membership | None, freezes: list[Freeze], facts: GymFacts) -> str:
    return _status(_facts(member, period, freezes, facts.timezone), facts)


def _status(status_facts: rules.StatusFacts, facts: GymFacts) -> str:
    return rules.membership_status(
        status_facts, facts.today, due_soon_days=facts.due_soon_days, inactive_after_days=facts.inactive_after_days
    )


def _status_inputs(
    session: Session, gym_id: UUID, member_ids: list[UUID] | None
) -> tuple[dict[UUID, Membership], dict[UUID, list[Freeze]]]:
    """Current periods and freezes for many members in two queries, so a list of any
    length costs the same (NFR-3 load test). None means every member of the gym."""
    periods = select(Membership).where(Membership.gym_id == gym_id, Membership.is_current)
    freeze_rows = select(Freeze).where(Freeze.gym_id == gym_id).order_by(Freeze.starts_on)
    if member_ids is not None:
        if not member_ids:
            return {}, {}
        periods = periods.where(Membership.member_id.in_(member_ids))
        freeze_rows = freeze_rows.where(Freeze.member_id.in_(member_ids))
    current = {p.member_id: p for p in session.scalars(periods)}
    freezes: dict[UUID, list[Freeze]] = {}
    for freeze in session.scalars(freeze_rows):
        freezes.setdefault(freeze.member_id, []).append(freeze)
    return current, freezes


def refresh_status(session: Session, gym_id: UUID, member_id: UUID) -> str:
    """Save the worked-out status for searching. Called after every change and daily."""
    member = get_member(session, gym_id, member_id)
    member.status_cached = status_of(session, member, gym_facts(session, gym_id))
    return member.status_cached


def refresh_all_statuses(session: Session, gym_id: UUID) -> int:
    """Daily job: save today's status for every member of one gym. Safe to repeat."""
    facts = gym_facts(session, gym_id)
    current, freezes = _status_inputs(session, gym_id, None)
    changed = 0
    for member in session.scalars(select(Member).where(Member.gym_id == gym_id)):
        status = _status_from(member, current.get(member.id), freezes.get(member.id, []), facts)
        if status != member.status_cached:
            member.status_cached = status
            changed += 1
    return changed


def photo_link(member: Member) -> str | None:
    return get_storage().link(member.photo_key) if member.photo_key else None


def describe_period(period: Membership, today: date, plan_name: str) -> dict[str, Any]:
    return {
        "id": period.id,
        "plan_id": period.plan_id,
        "plan_name": plan_name,
        "price_paise": period.price_paise,
        "starts_on": period.starts_on,
        "ends_on": period.ends_on,
        "is_activated": period.is_activated,
        "is_current": period.is_current,
        "balance_paise": period.balance_paise,
        "balance_due_on": period.balance_due_on,
        "source": period.source,
        "is_cancelled": period.cancelled_at is not None,
        "days_left": max(0, (period.ends_on - today).days + 1) if today <= period.ends_on else 0,
    }


def member_detail(session: Session, gym_id: UUID, member_id: UUID) -> dict[str, Any]:
    """Everything staff see about a member. Never health answers (rule 6)."""
    member = get_member(session, gym_id, member_id)
    facts = gym_facts(session, gym_id)
    names = {p.id: p.name for p in plans.list_plans(session, gym_id, include_unpriced=True)}
    history = periods(session, member_id)
    current = next((p for p in history if p.is_current), None)
    return {
        "id": member.id,
        "name": member.name,
        "mobile": member.mobile,
        "photo_url": photo_link(member),
        "date_of_birth": member.date_of_birth,
        "emergency_name": member.emergency_name,
        "emergency_mobile": member.emergency_mobile,
        "email": member.email,
        "address": member.address,
        "gender": member.gender,
        "joined_on": member.joined_on,
        "has_account": member.user_id is not None,
        "is_profile_complete": member.profile_completed_at is not None,
        "status": status_of(session, member, facts),
        "last_visit_on": member.last_visit_on,
        "is_removed": member.is_removed,
        "left_at": member.left_at,
        "promo_opt_out": member.promo_opt_out,
        "version": member.version,
        "current_period": describe_period(current, facts.today, names.get(current.plan_id, "")) if current else None,
        "periods": [describe_period(p, facts.today, names.get(p.plan_id, "")) for p in history],
        "freezes": [
            {"id": f.id, "starts_on": f.starts_on, "ends_on": f.ends_on, "days": f.days, "reason": f.reason}
            for f in freezes_for(session, member_id)
        ],
    }


def _cursor_encode(name: str, member_id: UUID) -> str:
    return base64.urlsafe_b64encode(f"{name}\x00{member_id}".encode()).decode()


def _cursor_decode(cursor: str) -> tuple[str, UUID]:
    try:
        name, raw_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("\x00")
        return name, UUID(raw_id)
    except (ValueError, UnicodeDecodeError) as exc:
        raise AppError("invalid_cursor", "That page link is no longer valid.", 422, "cursor") from exc


def list_members(
    session: Session, gym_id: UUID, *, query: str | None, status: str | None, cursor: str | None, limit: int | None
) -> dict[str, Any]:
    """MEM-5: search by name or mobile, filter by status. Cursor pages of 50, at most 100."""
    size = min(limit or DEFAULT_PAGE, MAX_PAGE)
    facts = gym_facts(session, gym_id)
    statement = select(Member).where(Member.gym_id == gym_id)
    if status == "removed":
        statement = statement.where(Member.is_removed)
    else:
        statement = statement.where(Member.is_removed.is_(False))
        if status == "not_visited":
            cutoff = facts.today - timedelta(days=get_settings().NOT_VISITED_DAYS)
            statement = statement.where(
                Member.status_cached.in_(("active", "due_soon")),
                or_(Member.last_visit_on.is_(None), Member.last_visit_on < cutoff),
            )
        elif status:
            if status not in LIST_FILTERS:
                raise AppError("invalid_input", "Unknown status filter.", 422, "status")
            statement = statement.where(Member.status_cached == status)
    if query and query.strip():
        term = query.strip()
        digits = "".join(ch for ch in term if ch.isdigit())
        conditions: list[ColumnElement[bool]] = [Member.name.ilike(f"%{term}%")]
        if len(digits) >= 3:
            conditions.append(Member.mobile.contains(digits))
        statement = statement.where(or_(*conditions))
    if cursor:
        name, member_id = _cursor_decode(cursor)
        statement = statement.where(
            or_(func.lower(Member.name) > name, (func.lower(Member.name) == name) & (Member.id > member_id))
        )
    rows = list(session.scalars(statement.order_by(func.lower(Member.name), Member.id).limit(size + 1)))
    page, has_more = rows[:size], len(rows) > size
    current, freezes = _status_inputs(session, gym_id, [m.id for m in page])
    items = []
    for member in page:
        period = current.get(member.id)
        items.append(
            {
                "id": member.id,
                "name": member.name,
                "mobile": member.mobile,
                "photo_url": photo_link(member),
                "status": _status_from(member, period, freezes.get(member.id, []), facts),
                "ends_on": period.ends_on if period else None,
                "last_visit_on": member.last_visit_on,
                "is_profile_complete": member.profile_completed_at is not None,
                "balance_paise": period.balance_paise if period else 0,
            }
        )
    next_cursor = _cursor_encode(page[-1].name.lower(), page[-1].id) if has_more else None
    return {"items": items, "next_cursor": next_cursor}


# --- Adding and editing ---------------------------------------------------------


def _find_by_mobile(session: Session, gym_id: UUID, mobile: str) -> Member | None:
    return session.scalars(select(Member).where(Member.gym_id == gym_id, Member.mobile == mobile)).first()


def create_period(
    session: Session,
    *,
    gym_id: UUID,
    member_id: UUID,
    plan_id: UUID,
    starts_on: date,
    source: str,
    start_reason: str | None = None,
    ends_on: date | None = None,
    price_paise: int | None = None,
    allow_unpriced: bool = False,
) -> Membership:
    """Make this the member's one current period, using the plan's current version (MEM-4)."""
    plan = (
        plans.get_plan(session, gym_id, plan_id) if allow_unpriced else plans.choosable_plan(session, gym_id, plan_id)
    )
    session.execute(
        update(Membership).where(Membership.member_id == member_id, Membership.is_current).values(is_current=False)
    )
    session.flush()
    period = Membership(
        id=new_id(),
        gym_id=gym_id,
        member_id=member_id,
        plan_id=plan.id,
        plan_version_id=plan.version_id,
        price_paise=price_paise
        if price_paise is not None
        else (plan.price_paise or 0) + (plan.joining_fee_paise if source == "new" else 0),
        starts_on=starts_on,
        ends_on=ends_on or rules.period_end(starts_on, plan.length_months),
        is_current=True,
        source=source,
        start_reason=start_reason,
        created_at=clock.now(),
    )
    session.add(period)
    session.flush()
    return period


def add_member(
    session: Session,
    *,
    gym_id: UUID,
    actor_id: UUID,
    name: str,
    raw_mobile: str,
    plan_id: UUID,
    starts_on: date,
    date_of_birth: date | None = None,
) -> Member:
    """MEM-1, USR-2: add a member by name, number, plan and start date. The gym's record
    works at once. An existing account gets a request to accept; a new number gets a link
    to sign up. Both arrive on WhatsApp."""
    gyms.require_members_allowed(session, gym_id)
    if not name.strip():
        raise AppError("invalid_input", "Enter the member's name.", 422, "name")
    mobile = normalise_mobile(raw_mobile)
    existing = _find_by_mobile(session, gym_id, mobile)
    if existing:
        code = "member_removed" if existing.is_removed else "member_exists"
        raise conflict(code, "A member with this number already exists.", {"member_id": str(existing.id)})
    member = Member(
        id=new_id(),
        gym_id=gym_id,
        name=name.strip(),
        mobile=mobile,
        date_of_birth=date_of_birth,
        joined_on=starts_on,
        created_by=actor_id,
        created_at=clock.now(),
    )
    session.add(member)
    session.flush()
    create_period(session, gym_id=gym_id, member_id=member.id, plan_id=plan_id, starts_on=starts_on, source="new")
    send_member_invitation(session, gym_id=gym_id, member=member, actor_id=actor_id)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="member.added",
        entity="member",
        entity_id=member.id,
        after={"name": member.name, "plan_id": str(plan_id), "starts_on": starts_on},
    )
    refresh_status(session, gym_id, member.id)
    return member


def send_member_invitation(session: Session, *, gym_id: UUID, member: Member, actor_id: UUID | None) -> str:
    """USR-2, MEM-9: a link to accept (existing account) or sign up (new number), then
    complete their own profile and consent."""
    has_account = identity.find_user_id(session, member.mobile) is not None
    return gyms.create_invitation(
        session,
        gym_id=gym_id,
        mobile=member.mobile,
        name=member.name,
        role="member",
        created_by=actor_id,
        subject_id=member.id,
        template="member_invitation" if has_account else "member_signup_link",
    )


@on_invitation_accepted("member")
def _link_account(session: Session, event: InvitationAccepted) -> None:
    """The person accepted: link their one account to the gym's member record (USR-1)."""
    if event.subject_id is None:
        return
    member = session.get(Member, event.subject_id)
    if member is not None and member.gym_id == event.gym_id and member.user_id is None:
        member.user_id = event.user_id


def link_account(session: Session, *, gym_id: UUID, member_id: UUID, user_id: UUID) -> None:
    """Joining by gym code when staff already added the number (USR-3)."""
    member = get_member(session, gym_id, member_id)
    if member.user_id is None:
        member.user_id = user_id


def find_member_by_mobile(session: Session, gym_id: UUID, mobile: str) -> Member | None:
    return _find_by_mobile(session, gym_id, mobile)


def find_member_for_user(session: Session, gym_id: UUID, user_id: UUID) -> Member | None:
    return session.scalars(select(Member).where(Member.gym_id == gym_id, Member.user_id == user_id)).first()


EDITABLE_BY_STAFF = (
    "name",
    "mobile",
    "date_of_birth",
    "emergency_name",
    "emergency_mobile",
    "email",
    "address",
    "gender",
    "promo_opt_out",
)


def update_member(
    session: Session, *, gym_id: UUID, actor_id: UUID, member_id: UUID, version: int, changes: dict[str, Any]
) -> Member:
    """Edit contact details. Two staff saving at once: the second is refused with the
    newer details (B4)."""
    member = get_member(session, gym_id, member_id, lock=True)
    if version != member.version:
        raise conflict("stale_version", "Someone else changed this member.", {"version": member.version})
    changes = {k: v for k, v in changes.items() if k in EDITABLE_BY_STAFF}
    if "mobile" in changes:
        changes["mobile"] = normalise_mobile(changes["mobile"])
        other = _find_by_mobile(session, gym_id, changes["mobile"])
        if other and other.id != member.id:
            raise conflict("member_exists", "Another member uses this number.", {"member_id": str(other.id)})
    if changes.get("emergency_mobile"):
        changes["emergency_mobile"] = normalise_mobile(changes["emergency_mobile"], field="emergency_mobile")
    if changes.get("promo_opt_out") is False and member.promo_opt_out:
        # MSG-7: staff may stop offers for a member who asks, never agree to them for one.
        raise AppError("only_the_member", "Only the member can agree to offers.", 422, "promo_opt_out")
    before = {k: getattr(member, k) for k in changes}
    for key, value in changes.items():
        setattr(member, key, value)
    member.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="member.edited",
        entity="member",
        entity_id=member_id,
        before=before,
        after=changes,
    )
    return member


def set_photo(session: Session, *, gym_id: UUID, actor_id: UUID, member_id: UUID, data: bytes) -> str:
    member = get_member(session, gym_id, member_id)
    key = f"gyms/{gym_id}/members/{member_id}/{new_id()}.jpg"
    get_storage().put(key, clean_photo(data), "image/jpeg")
    member.photo_key = key
    member.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="member.photo_changed",
        entity="member",
        entity_id=member_id,
    )
    return get_storage().link(key)


def remove_member(session: Session, *, gym_id: UUID, actor_id: UUID, member_id: UUID, reason: str | None) -> None:
    """MEM-6: hides the record and stops messages and automatic payments. History is kept."""
    member = get_member(session, gym_id, member_id, lock=True)
    if member.is_removed:
        return
    member.is_removed, member.removed_at, member.removed_reason = True, clock.now(), reason
    member.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="member.removed",
        entity="member",
        entity_id=member_id,
        reason=reason,
    )
    refresh_status(session, gym_id, member_id)


def restore_member(session: Session, *, gym_id: UUID, actor_id: UUID, member_id: UUID) -> None:
    member = get_member(session, gym_id, member_id, lock=True)
    if not member.is_removed:
        return
    member.is_removed, member.removed_at, member.removed_reason = False, None, None
    member.version += 1
    audit.record(
        session, gym_id=gym_id, actor_user_id=actor_id, action="member.restored", entity="member", entity_id=member_id
    )
    refresh_status(session, gym_id, member_id)


def mark_left(session: Session, *, gym_id: UUID, actor_id: UUID, member_id: UUID) -> None:
    """MEM-11: staff mark someone as left; they become Inactive and reminders stop."""
    member = get_member(session, gym_id, member_id, lock=True)
    # MEM-11: only an expired member can be marked as left; others are still paid up.
    if status_of(session, member, gym_facts(session, gym_id)) != "expired":
        raise conflict("not_expired", "Only an expired member can be marked as left.")
    member.left_at = clock.now()
    member.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="member.marked_left",
        entity="member",
        entity_id=member_id,
    )
    refresh_status(session, gym_id, member_id)


def clear_left(session: Session, gym_id: UUID, member_id: UUID) -> None:
    """Inactive → Expired when staff check a returning member in (lifecycle diagram)."""
    member = get_member(session, gym_id, member_id)
    if member.left_at is not None:
        member.left_at = None


def record_visit_day(session: Session, gym_id: UUID, member_id: UUID, visit_day: date) -> None:
    member = get_member(session, gym_id, member_id)
    if member.last_visit_on is None or visit_day > member.last_visit_on:
        member.last_visit_on = visit_day


# --- The member's own view ------------------------------------------------------


def own_profile(session: Session, gym_id: UUID, user_id: UUID) -> dict[str, Any]:
    """What a member sees of their own gym record: never other members, never staff notes."""
    member = find_member_for_user(session, gym_id, user_id)
    if member is None:
        raise not_found("member")
    # Part A: details already in the person's account carry over, so they are not asked twice.
    account = identity.get_user(session, user_id)
    return {
        "name": member.name,
        "mobile": member.mobile,
        "date_of_birth": member.date_of_birth or account.date_of_birth,
        "emergency_name": member.emergency_name,
        "emergency_mobile": member.emergency_mobile,
        "email": member.email or account.email,
        "address": member.address,
        "gender": member.gender,
        "promo_opt_out": member.promo_opt_out,
        "is_profile_complete": member.profile_completed_at is not None,
    }


OWN_PROFILE_FIELDS = ("date_of_birth", "emergency_name", "emergency_mobile", "email", "address", "gender")


def complete_own_profile(
    session: Session,
    *,
    gym_id: UUID,
    user_id: UUID,
    values: dict[str, Any],
    accepted_notice: bool,
    allow_promotions: bool,
    raw_parent_mobile: str | None,
) -> Member | None:
    """MEM-9: the member completes their details and consent from the link. Under 18, a
    parent agrees first: until they have, nothing is saved, the parent is asked on their
    own phone, and None is returned."""
    member = find_member_for_user(session, gym_id, user_id)
    if member is None:
        raise forbidden()
    if not accepted_notice:
        raise AppError("consent_required", "Please read and accept the privacy notice.", 422, "accepted_notice")
    birth = values.get("date_of_birth")
    if birth is None:
        raise AppError("invalid_input", "Enter your birth date.", 422, "date_of_birth")
    if not values.get("emergency_name") or not values.get("emergency_mobile"):
        raise AppError("invalid_input", "Add an emergency contact.", 422, "emergency_name")
    values["emergency_mobile"] = normalise_mobile(values["emergency_mobile"], field="emergency_mobile")
    identity.require_old_enough(birth)
    account = identity.get_user(session, user_id)
    today = clock.now().date()
    # The account's birth date counts too, and a parent's yes saves the date in the link: being
    # under 18 cannot be typed away.
    birth_under_18 = next((b for b in (birth, account.date_of_birth) if identity.is_minor(b, today)), None)
    if birth_under_18 and not identity.has_parents_consent(session, user_id):
        identity.ask_parent(
            session,
            child_name=account.name,
            child_mobile=account.mobile,
            date_of_birth=birth_under_18,
            parent_mobile=identity.parents_number(raw_parent_mobile, account.mobile),
        )
        return None
    allow_promotions = allow_promotions and birth_under_18 is None
    for key in OWN_PROFILE_FIELDS:
        if key in values:
            setattr(member, key, values[key])
    member.promo_opt_out = not allow_promotions
    member.profile_completed_at = clock.now()
    member.version += 1
    identity.record_consent(session, user_id, "privacy_notice")
    if allow_promotions:
        identity.record_consent(session, user_id, "promotional_messages")
    else:
        identity.withdraw_consent(session, user_id, "promotional_messages")
    return member


# --- Periods, for billing (PAY-2, PAY-3, B1) -------------------------------------


@dataclass(frozen=True)
class PeriodView:
    id: UUID
    plan_id: UUID
    price_paise: int
    starts_on: date
    ends_on: date
    is_activated: bool
    balance_paise: int
    source: str


def _view(period: Membership) -> PeriodView:
    return PeriodView(
        period.id,
        period.plan_id,
        period.price_paise,
        period.starts_on,
        period.ends_on,
        period.is_activated,
        period.balance_paise,
        period.source,
    )


def period_views(session: Session, member_id: UUID) -> list[PeriodView]:
    return [_view(p) for p in periods(session, member_id)]


def member_names(session: Session, gym_id: UUID, member_ids: list[UUID]) -> dict[UUID, str]:
    if not member_ids:
        return {}
    rows = session.execute(select(Member.id, Member.name).where(Member.gym_id == gym_id, Member.id.in_(member_ids)))
    return {row.id: row.name for row in rows}


def period_end(starts_on: date, months: int) -> date:
    """B9 period arithmetic, for other modules' quotes."""
    return rules.period_end(starts_on, months)


def lock_member(session: Session, gym_id: UUID, member_id: UUID) -> Member:
    """Lock the member row so two payments for one member are recorded one after the other."""
    return get_member(session, gym_id, member_id, lock=True)


def current_period_view(session: Session, member_id: UUID) -> PeriodView | None:
    period = current_period(session, member_id)
    return _view(period) if period else None


def suggest_renewal_start(session: Session, gym_id: UUID, member_id: UUID, *, paid_on: date | None = None) -> date:
    """B1: early payment continues from the end date; after expiry, from the old end date
    if they kept visiting, otherwise from the payment date (today unless given: a gateway
    payment confirmed late counts from when it was paid)."""
    member = get_member(session, gym_id, member_id)
    day = paid_on or gym_facts(session, gym_id).today
    period = current_period(session, member_id)
    if period is None:
        return day
    visited_after = member.last_visit_on is not None and member.last_visit_on > period.ends_on
    return rules.renewal_start(day, period.ends_on, visited_after)


def start_renewal(
    session: Session, *, gym_id: UUID, member_id: UUID, plan_id: UUID, starts_on: date, reason: str | None
) -> PeriodView:
    """A new period on the plan's current fee (MEM-4). No joining fee on a renewal."""
    period = create_period(
        session,
        gym_id=gym_id,
        member_id=member_id,
        plan_id=plan_id,
        starts_on=starts_on,
        source="renewal",
        start_reason=reason,
    )
    return _view(period)


def set_period_payment_state(
    session: Session,
    *,
    gym_id: UUID,
    period_id: UUID,
    balance_paise: int,
    balance_due_on: date | None,
    is_activated: bool,
) -> None:
    """Record what is still owed on a period and whether its days count as paid."""
    period = session.get(Membership, period_id, with_for_update=True)
    if period is None or period.gym_id != gym_id:
        raise not_found("membership")
    period.balance_paise = balance_paise
    period.balance_due_on = balance_due_on if balance_paise > 0 else None
    if is_activated and not period.is_activated:
        period.activated_at = clock.now()
        # Lifecycle "Inactive → Active: payment received": paying again means they are
        # back, so reminders and status follow the new period.
        get_member(session, gym_id, period.member_id).left_at = None
    period.is_activated = is_activated
    refresh_status(session, gym_id, period.member_id)


def cancel_period(session: Session, *, gym_id: UUID, period_id: UUID) -> None:
    """A renewal whose only payment was voided never happened: the period before it
    becomes current again, with its dates unchanged."""
    period = session.get(Membership, period_id, with_for_update=True)
    if period is None or period.gym_id != gym_id or period.cancelled_at is not None:
        return
    period.cancelled_at, period.is_current = clock.now(), False
    session.flush()
    previous = session.scalars(
        select(Membership)
        .where(Membership.member_id == period.member_id, Membership.cancelled_at.is_(None))
        .order_by(Membership.starts_on.desc(), Membership.created_at.desc())
    ).first()
    if previous is not None:
        previous.is_current = True
    refresh_status(session, gym_id, period.member_id)


def freeze_membership(
    session: Session,
    *,
    gym_id: UUID,
    actor_id: UUID,
    member_id: UUID,
    starts_on: date,
    days: int,
    reason: str | None,
    max_days: int,
) -> Freeze:
    """MEM-7: the owner freezes the current paid period; its end date moves by `days`."""
    lock_member(session, gym_id, member_id)
    period = current_period(session, member_id)
    today = gym_facts(session, gym_id).today
    if period is None or not period.is_activated:
        raise conflict("not_active", "Only a paid membership can be frozen.")
    if not 1 <= days <= max_days:
        raise AppError("invalid_freeze_days", f"Freeze for 1 to {max_days} days.", 422, "days")
    if starts_on < today or starts_on > period.ends_on:
        raise AppError("invalid_freeze_start", "Start the freeze between today and the end date.", 422, "starts_on")
    ends_on = starts_on + timedelta(days=days - 1)
    for existing in freezes_for(session, member_id):
        if existing.membership_id == period.id and existing.starts_on <= ends_on and starts_on <= existing.ends_on:
            raise conflict("freeze_overlaps", "This overlaps an existing freeze.")
    freeze = Freeze(
        id=new_id(),
        gym_id=gym_id,
        membership_id=period.id,
        member_id=member_id,
        starts_on=starts_on,
        ends_on=ends_on,
        days=days,
        reason=reason,
        created_by=actor_id,
        created_at=clock.now(),
    )
    session.add(freeze)
    before = period.ends_on
    period.ends_on = rules.freeze_end(period.ends_on, days)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="membership.frozen",
        entity="member",
        entity_id=member_id,
        before={"ends_on": before},
        after={"ends_on": period.ends_on, "from": starts_on, "days": days},
        reason=reason,
    )
    session.flush()
    refresh_status(session, gym_id, member_id)
    return freeze


# --- Reminders ------------------------------------------------------------------


@dataclass(frozen=True)
class RenewalDue:
    member_id: UUID
    name: str
    mobile: str
    ends_on: date
    status: str


def renewals_ending_between(session: Session, gym_id: UUID, first: date, last: date) -> list[RenewalDue]:
    """Members whose current paid period ends between two dates, for reminders and the
    call list (MSG-1, MSG-2). A renewal paid in advance becomes the current period, so
    a member who has paid drops out here at once (MSG-3)."""
    facts = gym_facts(session, gym_id)
    rows = session.execute(
        select(Member, Membership)
        .join(Membership, (Membership.member_id == Member.id) & Membership.is_current)
        .where(
            Member.gym_id == gym_id,
            Member.is_removed.is_(False),
            Member.left_at.is_(None),
            Membership.is_activated,
            Membership.ends_on.between(first, last),
        )
        .order_by(Membership.ends_on, Member.name)
    )
    found = [(member, period) for member, period in rows]
    _, freezes = _status_inputs(session, gym_id, [member.id for member, _ in found])
    return [
        RenewalDue(
            member.id,
            member.name,
            member.mobile,
            period.ends_on,
            _status_from(member, period, freezes.get(member.id, []), facts),
        )
        for member, period in found
    ]


def own_records(session: Session, user_id: UUID) -> Iterator[Member]:
    """The signed-in person's record in each gym they belong or belonged to. While the
    caller handles one, the session acts in that gym; it then flushes and moves on."""
    for gym_id in gyms.member_gym_ids(session, user_id):
        with acting_in_gym(session, gym_id):
            member = find_member_for_user(session, gym_id, user_id)
            if member is not None:
                yield member
                session.flush()


def set_offers(session: Session, user_id: UUID, is_allowed: bool) -> None:
    """MSG-7: the person's own choice about offers, for every gym they belong to; saying no
    is as easy as saying yes. Payment notices are sent whatever it says. Raises 422
    offers_need_adult: nobody under 18 gets offers (DPDP Act s. 9)."""
    today = clock.now().date()
    births = [identity.get_user(session, user_id).date_of_birth]
    for member in own_records(session, user_id):
        member.promo_opt_out = not is_allowed
        births.append(member.date_of_birth)
    if not is_allowed:
        identity.withdraw_consent(session, user_id, "promotional_messages")
    elif any(identity.is_minor(birth, today) for birth in births):
        raise AppError("offers_need_adult", "Offers are only for people aged 18 or over.", 422)
    else:
        identity.record_consent(session, user_id, "promotional_messages")


# --- Attendance -----------------------------------------------------------------


@dataclass(frozen=True)
class RatePeriod:
    """What the productivity rate needs about the current period (B9)."""

    starts_on: date
    ends_on: date
    frozen: list[tuple[date, date]]


def rate_period(session: Session, member_id: UUID) -> RatePeriod | None:
    """The current paid period with its frozen days, or None before the first payment."""
    period = current_period(session, member_id)
    if period is None or not period.is_activated:
        return None
    frozen = [(f.starts_on, f.ends_on) for f in freezes_for(session, member_id) if f.membership_id == period.id]
    return RatePeriod(period.starts_on, period.ends_on, frozen)


def adult_birth_date(session: Session, gym_id: UUID, user_id: UUID) -> date | None:
    """The member's birth date from the gym record, for the under-18 check (B11)."""
    member = find_member_for_user(session, gym_id, user_id)
    return member.date_of_birth if member else None


def set_last_visit_day(session: Session, gym_id: UUID, member_id: UUID, visit_day: date | None) -> None:
    """After an undo or correction the last visit can move back, which can change status."""
    get_member(session, gym_id, member_id).last_visit_on = visit_day


@dataclass(frozen=True)
class DeviceMember:
    """What an entrance device keeps about a member (B8 "What the device saves"): never
    a mobile number, payment, health answer or address."""

    id: UUID
    name: str
    photo_key: str | None
    ends_on: date | None
    status: str
    is_removed: bool
    changed_at: datetime


def device_members(session: Session, gym_id: UUID, changed_after: datetime | None) -> list[DeviceMember]:
    """ATT-10: every member for a first download (removed ones left out), or every
    member changed after `changed_after`, removed ones included so the device drops them."""
    query = (
        select(Member, Membership.ends_on, Membership.is_activated)
        .outerjoin(Membership, (Membership.member_id == Member.id) & Membership.is_current)
        .where(Member.gym_id == gym_id)
        .order_by(Member.sync_changed_at, Member.id)
    )
    if changed_after is None:
        query = query.where(Member.is_removed.is_(False))
    else:
        query = query.where(Member.sync_changed_at > changed_after)
    return [
        DeviceMember(
            id=m.id,
            name=m.name,
            photo_key=m.photo_key,
            ends_on=ends_on if is_activated else None,
            status=m.status_cached,
            is_removed=m.is_removed,
            changed_at=m.sync_changed_at,
        )
        for m, ends_on, is_activated in session.execute(query)
    ]


def photo_link_for_key(photo_key: str, seconds: int) -> str:
    return get_storage().link(photo_key, seconds)


# --- Home screens (DSH-1, DSH-2, DSH-5) ---------------------------------------------


@dataclass(frozen=True)
class MemberSnapshot:
    """One member as the dashboard needs it, with status worked out from today's dates."""

    id: UUID
    name: str
    mobile: str
    status: str
    period_id: UUID | None
    plan_id: UUID | None
    price_paise: int
    starts_on: date | None
    ends_on: date | None
    is_activated: bool
    balance_paise: int
    balance_due_on: date | None
    last_visit_on: date | None
    frozen: list[tuple[date, date]]


def member_snapshots(session: Session, gym_id: UUID) -> list[MemberSnapshot]:
    """Every member who is not removed, in three queries whatever the gym's size. The
    status is worked out now (B9), not read from the saved copy. Plain rows, not model
    objects: building those was most of the owner's home and analytics time under load."""
    facts = gym_facts(session, gym_id)
    people = session.execute(
        select(Member.id, Member.name, Member.mobile, Member.left_at, Member.last_visit_on).where(
            Member.gym_id == gym_id, Member.is_removed.is_(False)
        )
    )
    current = {
        row.member_id: row
        for row in session.execute(
            select(
                Membership.member_id,
                Membership.id,
                Membership.plan_id,
                Membership.price_paise,
                Membership.starts_on,
                Membership.ends_on,
                Membership.is_activated,
                Membership.balance_paise,
                Membership.balance_due_on,
            ).where(Membership.gym_id == gym_id, Membership.is_current)
        )
    }
    frozen: dict[UUID, list[tuple[date, date]]] = {}
    freeze_rows = select(Freeze.member_id, Freeze.membership_id, Freeze.starts_on, Freeze.ends_on)
    for row in session.execute(freeze_rows.where(Freeze.gym_id == gym_id).order_by(Freeze.starts_on)):
        held = current.get(row.member_id)
        if held is not None and row.membership_id == held.id:
            frozen.setdefault(row.member_id, []).append((row.starts_on, row.ends_on))
    snapshots = []
    for member in people:
        period = current.get(member.id)
        own = tuple(frozen.get(member.id, []))
        status_facts = _status_facts(
            rules.Period(period.starts_on, period.ends_on, period.is_activated) if period else None,
            own,
            is_removed=False,
            left_at=member.left_at,
            last_visit_on=member.last_visit_on,
        )
        snapshots.append(
            MemberSnapshot(
                id=member.id,
                name=member.name,
                mobile=member.mobile,
                status=_status(status_facts, facts),
                period_id=period.id if period else None,
                plan_id=period.plan_id if period else None,
                price_paise=period.price_paise if period else 0,
                starts_on=period.starts_on if period else None,
                ends_on=period.ends_on if period else None,
                is_activated=bool(period and period.is_activated),
                balance_paise=period.balance_paise if period else 0,
                balance_due_on=period.balance_due_on if period else None,
                last_visit_on=member.last_visit_on,
                frozen=list(own),
            )
        )
    return snapshots


# Re-exported last: joining.py builds on the functions above.
@dataclass(frozen=True)
class PickableMember:
    id: UUID
    name: str
    user_id: UUID | None


def pickable_members(session: Session, gym_id: UUID, query: str, limit: int) -> list[PickableMember]:
    """TRN-3: current members a trainer can ask, by name, with whether they have an
    account. Names only: a trainer sees nothing else before a member accepts."""
    statement = select(Member.id, Member.name, Member.user_id).where(
        Member.gym_id == gym_id, Member.is_removed.is_(False), Member.left_at.is_(None)
    )
    if query.strip():
        statement = statement.where(Member.name.ilike(f"%{query.strip()}%"))
    rows = session.execute(statement.order_by(func.lower(Member.name), Member.id).limit(limit))
    return [PickableMember(r.id, r.name, r.user_id) for r in rows]


@dataclass(frozen=True)
class PaidPeriod:
    member_id: UUID
    plan_id: UUID
    starts_on: date
    ends_on: date
    # The day the first payment made the period count, in the gym's time zone.
    paid_on: date
    source: str


def paid_periods(session: Session, gym_id: UUID) -> list[PaidPeriod]:
    """Every paid, not cancelled period of members who are not removed, for the owner's
    analytics (renewals, retention, new members). One query."""
    tz = ZoneInfo(gym_facts(session, gym_id).timezone)
    rows = session.execute(
        select(
            Membership.member_id,
            Membership.plan_id,
            Membership.starts_on,
            Membership.ends_on,
            Membership.activated_at,
            Membership.source,
        )
        .join(Member, Member.id == Membership.member_id)
        .where(
            Membership.gym_id == gym_id,
            Membership.is_activated,
            Membership.cancelled_at.is_(None),
            Member.is_removed.is_(False),
        )
    )
    return [
        PaidPeriod(
            r.member_id,
            r.plan_id,
            r.starts_on,
            r.ends_on,
            r.activated_at.astimezone(tz).date() if r.activated_at else r.starts_on,
            r.source,
        )
        for r in rows
    ]


from app.modules.members.joining import JoinOutcome as JoinOutcome  # noqa: E402
from app.modules.members.joining import approve_join_request as approve_join_request  # noqa: E402
from app.modules.members.joining import join_with_code as join_with_code  # noqa: E402
from app.modules.members.joining import leave_gym as leave_gym  # noqa: E402
