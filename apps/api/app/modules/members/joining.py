"""Joining and leaving a gym (USR-3, USR-4, USR-7, USR-8), and the person's gym records in
their data download and account deletion (USR-15).

The requests and the gym code belong to gyms; the member records they create or change
belong here. service.py re-exports these, so other modules still import only service.py.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.db import acting_in_gym, set_scope
from app.core.errors import conflict, not_found
from app.core.ids import new_id
from app.integrations.storage import get_storage
from app.modules.audit import service as audit
from app.modules.gyms import service as gyms
from app.modules.identity import service as identity
from app.modules.members.events import MemberLeft, publish_member_left
from app.modules.members.models import Member
from app.modules.members.service import (
    create_period,
    current_period,
    find_member_by_mobile,
    find_member_for_user,
    period_views,
    refresh_status,
)
from app.modules.messages import service as messages
from app.modules.plans import service as plans


@dataclass(frozen=True)
class JoinOutcome:
    """'joined' when the code joined at once, 'open' while the owner decides."""

    status: str
    gym: gyms.CodedGym
    request_id: UUID | None


def _admit(session: Session, *, gym_id: UUID, member: Member, user_id: UUID, actor_id: UUID, action: str) -> None:
    """Link the person's one account to the gym's record and give them the member role,
    which is what makes gym features appear (USR-1, USR-7)."""
    if member.user_id not in (None, user_id):
        raise conflict("member_linked_elsewhere", "This member record belongs to another account.")
    member.user_id = user_id
    gyms.grant_role(session, gym_id=gym_id, user_id=user_id, role="member", name=member.name, mobile=member.mobile)
    audit.record(session, gym_id=gym_id, actor_user_id=actor_id, action=action, entity="member", entity_id=member.id)


def join_with_code(
    session: Session,
    *,
    user_id: UUID,
    raw_code: str,
    route: str,
    share_date_of_birth: bool,
) -> JoinOutcome:
    """USR-3: the person sends the gym's code. If staff already added their number and the
    record is current, the code joins them at once with no second approval. Otherwise
    the owner gets a request holding only what the person chose to share. Sending it
    again changes nothing. Raises 409 already_member, and the code errors of
    gyms.gym_for_code (404 join_code_unknown, 429 too_many_attempts)."""
    gym = gyms.gym_for_code(session, user_id=user_id, raw_code=raw_code)
    if gyms.holds_role(session, gym.id, user_id, "member"):
        raise conflict("already_member", "You are already a member of this gym.")
    account = identity.get_user(session, user_id)
    # Acting in the gym for a moment to look for the record staff may have made; the
    # changes are flushed before the scope returns to the person.
    with acting_in_gym(session, gym.id):
        member = find_member_by_mobile(session, gym.id, account.mobile)
        if (
            member is not None
            and not member.is_removed
            and member.left_at is None
            and member.user_id in (None, user_id)
        ):
            _admit(session, gym_id=gym.id, member=member, user_id=user_id, actor_id=user_id, action="member.joined")
            session.flush()
            return JoinOutcome("joined", gym, None)
    request = gyms.create_join_request(
        session,
        gym_id=gym.id,
        user_id=user_id,
        route=route,
        name=account.name,
        mobile=account.mobile,
        date_of_birth=account.date_of_birth if share_date_of_birth else None,
    )
    return JoinOutcome("open", gym, request.id)


def approve_join_request(
    session: Session, *, gym_id: UUID, actor_id: UUID, request_id: UUID, plan_id: UUID, starts_on: date
) -> UUID:
    """USR-4: the owner approves with a plan. The person becomes a member with the status
    Pending payment, and Active once the fee is recorded (Part A "How someone joins").
    A number is unique in a gym, so a returning person's old record comes back with a
    new period; someone staff added meanwhile keeps their current period. Returns the
    member id. Raises the errors of gyms.open_request_to_decide and of choosing a plan."""
    request = gyms.open_request_to_decide(session, gym_id, request_id)
    gyms.require_members_allowed(session, gym_id)
    member = find_member_by_mobile(session, gym_id, request.mobile)
    if member is None:
        member = Member(
            id=new_id(),
            gym_id=gym_id,
            name=request.name,
            mobile=request.mobile,
            date_of_birth=request.date_of_birth,
            joined_on=starts_on,
            created_by=actor_id,
            created_at=clock.now(),
        )
        session.add(member)
        session.flush()
        create_period(session, gym_id=gym_id, member_id=member.id, plan_id=plan_id, starts_on=starts_on, source="new")
    elif member.is_removed or member.left_at is not None:
        member.is_removed, member.removed_at, member.removed_reason = False, None, None
        member.left_at = None
        member.version += 1
        create_period(session, gym_id=gym_id, member_id=member.id, plan_id=plan_id, starts_on=starts_on, source="new")
    _admit(session, gym_id=gym_id, member=member, user_id=request.user_id, actor_id=actor_id, action="member.approved")
    gyms.record_decision(session, request, status="approved", actor_id=actor_id, member_id=member.id)
    refresh_status(session, gym_id, member.id)
    period = current_period(session, member.id)
    messages.notify_member(
        session,
        gym_id=gym_id,
        member_id=member.id,
        mobile=member.mobile,
        name=member.name,
        template="join_approved",
        params={"plan": plans.get_plan(session, gym_id, period.plan_id if period else plan_id).name},
        dedupe_key=f"approved:{request.id}",
    )
    return member.id


def leave_gym(session: Session, *, user_id: UUID, gym_id: UUID) -> None:
    """USR-8: the person leaves from the app. Their member role ends at once, so gym
    features go (USR-7). The gym keeps the record, visits and payments; training stays
    the person's. The record turns Inactive, so reminders stop, and MemberLeft lets
    attendance cancel their QR code and card. Raises 404 unless they are a member there."""
    if not gyms.holds_role(session, gym_id, user_id, "member"):
        raise not_found("gym")
    set_scope(session, gym_id=gym_id, user_id=user_id)
    gyms.revoke_role(session, gym_id=gym_id, user_id=user_id, role="member")
    member = find_member_for_user(session, gym_id, user_id)
    if member is None:
        return
    if member.left_at is None:
        member.left_at = clock.now()
        member.version += 1
        audit.record(
            session, gym_id=gym_id, actor_user_id=user_id, action="member.left", entity="member", entity_id=member.id
        )
        refresh_status(session, gym_id, member.id)
    # Published even when staff had already marked them left: the role has only now
    # ended, so QR codes, cards and trainer access must end now too.
    publish_member_left(session, MemberLeft(gym_id=gym_id, member_id=member.id, user_id=user_id))
    session.flush()


# --- The person's data (USR-15, Part A "Privacy") --------------------------------------


@identity.privacy.exports("gym_records")
def _export_gym_records(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    """Each gym's record of the person, as the gym holds it, with its periods."""
    records = []
    for gym_id in gyms.member_gym_ids(session, user_id):
        with acting_in_gym(session, gym_id):
            member = find_member_for_user(session, gym_id, user_id)
            if member is None:
                continue
            records.append(
                {
                    "gym": gyms.get_gym(session, gym_id).name,
                    "name": member.name,
                    "mobile": member.mobile,
                    "date_of_birth": member.date_of_birth,
                    "emergency_name": member.emergency_name,
                    "emergency_mobile": member.emergency_mobile,
                    "email": member.email,
                    "address": member.address,
                    "gender": member.gender,
                    "joined_on": member.joined_on,
                    "left_at": member.left_at,
                    "periods": [
                        {
                            "starts_on": p.starts_on,
                            "ends_on": p.ends_on,
                            "price_paise": p.price_paise,
                            "is_paid": p.is_activated,
                            "balance_paise": p.balance_paise,
                        }
                        for p in period_views(session, member.id)
                    ],
                }
            )
    return records


@identity.privacy.erases
def _erase_gym_records(session: Session, user_id: UUID) -> None:
    """Account deletion: leave every gym, then erase the personal details each gym holds.
    The name and number stay, because payments and receipts must be kept as tax law
    requires (Part A "Privacy"); visits and payments stay as the gym's records."""
    for gym_id in gyms.member_gym_ids(session, user_id):
        with acting_in_gym(session, gym_id):
            if gyms.holds_role(session, gym_id, user_id, "member"):
                leave_gym(session, user_id=user_id, gym_id=gym_id)
            member = find_member_for_user(session, gym_id, user_id)
            if member is None:
                continue
            if member.photo_key:
                get_storage().delete(member.photo_key)
            member.photo_key = None
            member.date_of_birth = member.email = member.address = member.gender = None
            member.emergency_name = member.emergency_mobile = None
            member.user_id = None
            member.version += 1
            audit.record(
                session,
                gym_id=gym_id,
                actor_user_id=None,
                action="member.details_erased",
                entity="member",
                entity_id=member.id,
            )
            session.flush()
