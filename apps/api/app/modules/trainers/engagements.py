"""Engagements (TRN-3, TRN-7, USR-14): a trainer asks, the member accepts and chooses what
to share, and either side can end it.

Before acceptance the trainer sees only the member's name (Part A). Once accepted the
trainer sees the trainee's attendance (gym data) and only the training data the person
shares; the database policies allow the same reads and no more (B4).
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.features import features_for
from app.core.ids import new_id
from app.core.settings import get_settings
from app.modules.attendance import service as attendance
from app.modules.audit import service as audit
from app.modules.gyms import service as gyms
from app.modules.members import service as members
from app.modules.members.events import MemberLeft, on_member_left
from app.modules.messages import service as messages
from app.modules.trainers import assignments, diet, fees, profiles, rules
from app.modules.trainers.models import Engagement, Trainer
from app.modules.training import service as training

OPEN = ("proposed", "active")
PICK_LIMIT = 30


def describe(engagement: Engagement) -> dict[str, Any]:
    return {
        "id": engagement.id,
        "status": engagement.status,
        "shares": list(engagement.shares),
        "proposed_at": engagement.proposed_at,
        "accepted_at": engagement.accepted_at,
        "ended_at": engagement.ended_at,
        "end_reason": engagement.end_reason,
        "version": engagement.version,
    }


def _open_with(session: Session, trainer_id: UUID, member_id: UUID) -> Engagement | None:
    return session.scalars(
        select(Engagement).where(
            Engagement.trainer_id == trainer_id, Engagement.member_id == member_id, Engagement.status.in_(OPEN)
        )
    ).first()


# --- The trainer's side ----------------------------------------------------------------


def pickable_members(session: Session, *, gym_id: UUID, user_id: UUID, query: str) -> list[dict[str, Any]]:
    """TRN-3: the gym's members by name only, with this trainer's request state."""
    trainer = profiles.own_trainer(session, gym_id, user_id)
    people = members.pickable_members(session, gym_id, query, PICK_LIMIT)
    states = {
        e.member_id: e.status
        for e in session.scalars(
            select(Engagement).where(Engagement.trainer_id == trainer.id, Engagement.status.in_(OPEN))
        )
    }
    return [
        {"member_id": p.id, "name": p.name, "has_account": p.user_id is not None, "state": states.get(p.id)}
        for p in people
        if p.user_id != user_id
    ]


def trainer_engagements(session: Session, *, gym_id: UUID, user_id: UUID) -> list[dict[str, Any]]:
    """TRN-3, TRN-12: the trainer's open requests and trainees, with done and missed."""
    trainer = profiles.own_trainer(session, gym_id, user_id)
    rows = list(
        session.scalars(
            select(Engagement)
            .where(Engagement.trainer_id == trainer.id, Engagement.status.in_(OPEN))
            .order_by(Engagement.status, Engagement.proposed_at)
        )
    )
    names = members.member_names(session, gym_id, [r.member_id for r in rows])
    active = [r.id for r in rows if r.status == "active"]
    progress = assignments.progress_by_engagement(session, gym_id, active)
    has_fees = features_for(gym_id)["trainer_fees"]
    return [
        {
            **describe(r),
            "member_id": r.member_id,
            "member_name": names.get(r.member_id, ""),
            "progress": progress.get(r.id),
            # TRN-6, TRN-8: the training fee's own status; None while fees are off.
            "fee_status": fees.fee_status(session, gym_id, r) if has_fees and r.status == "active" else None,
        }
        for r in rows
    ]


def propose(session: Session, *, gym_id: UUID, user_id: UUID, member_id: UUID) -> Engagement:
    """TRN-3: the trainer asks a member, who is told on WhatsApp. Needs a complete
    profile (TRN-9) and a member with an account who is still in the gym. Raises 409
    trainer_profile_incomplete, member_has_no_account or already_asked, and 404 for a
    member of another gym, a removed one or one who left."""
    trainer = profiles.own_trainer(session, gym_id, user_id, lock=True)
    profiles.require_ready(trainer)
    member = members.get_member(session, gym_id, member_id)
    if member.is_removed or member.left_at is not None or member.user_id == user_id:
        raise not_found("member")
    if member.user_id is None:
        raise conflict(
            "member_has_no_account", "This member has no account yet. Ask the front desk to send their sign-up link."
        )
    if _open_with(session, trainer.id, member.id) is not None:
        raise conflict("already_asked", "You have already asked this member, or already train them.")
    _check_cooldown(session, trainer.id, member.id)
    engagement = Engagement(
        id=new_id(),
        gym_id=gym_id,
        trainer_id=trainer.id,
        member_id=member.id,
        user_id=member.user_id,
        status="proposed",
        shares=[],
        proposed_at=clock.now(),
    )
    session.add(engagement)
    messages.notify_member(
        session,
        gym_id=gym_id,
        member_id=member.id,
        mobile=member.mobile,
        name=member.name,
        template="trainer_request",
        params={"trainer_name": trainer.name},
        dedupe_key=f"request:{engagement.id}",
    )
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=user_id,
        action="engagement.proposed",
        entity="engagement",
        entity_id=engagement.id,
        after={"trainer_id": str(trainer.id), "member_id": str(member.id)},
    )
    session.flush()
    return engagement


def _check_cooldown(session: Session, trainer_id: UUID, member_id: UUID) -> None:
    """TRN-3: after a "no", a stop or a withdrawn request, the same trainer waits before
    asking again. Raises 409 asked_recently."""
    since = clock.now() - timedelta(days=get_settings().TRAINER_REQUEST_COOLDOWN_DAYS)
    recent = session.scalars(
        select(Engagement.id).where(
            Engagement.trainer_id == trainer_id,
            Engagement.member_id == member_id,
            # Endings because someone left the gym do not count: a returning member may be asked.
            or_(Engagement.status == "declined", Engagement.end_reason.in_(("member", "trainer"))),
            Engagement.ended_at > since,
        )
    ).first()
    if recent is not None:
        raise conflict("asked_recently", "You asked this member recently. Try again in a few days.")


def trainee_view(session: Session, *, gym_id: UUID, user_id: UUID, engagement_id: UUID) -> dict[str, Any]:
    """TRN-6, TRN-12, APP-6: one trainee for their trainer. A request not yet accepted
    shows the name alone; an active trainee adds attendance, the training fee, what the
    person shares, the assignments with done and missed, and the diet plan. Raises
    not_found."""
    trainer = profiles.own_trainer(session, gym_id, user_id)
    engagement = session.get(Engagement, engagement_id)
    if (
        engagement is None
        or engagement.gym_id != gym_id
        or engagement.trainer_id != trainer.id
        or engagement.status not in OPEN
    ):
        raise not_found("engagement")
    name = members.member_names(session, gym_id, [engagement.member_id]).get(engagement.member_id, "")
    view: dict[str, Any] = {"engagement": describe(engagement), "member_name": name}
    if engagement.status != "active":
        return view | {"attendance": None, "shared": None, "assignments": None, "fees": None, "diet": None}
    has_fees = features_for(gym_id)["trainer_fees"]
    return view | {
        "attendance": _attendance(session, gym_id, engagement.member_id),
        "shared": training.shared_overview(session, engagement.user_id, engagement.shares),
        "assignments": assignments.for_engagement(session, gym_id, engagement.id),
        "fees": fees.fee_view(session, gym_id, engagement, trainer) if has_fees else None,
        "diet": diet.trainee_diet(session, engagement),
    }


def _attendance(session: Session, gym_id: UUID, member_id: UUID) -> dict[str, Any]:
    """Counted visits and the attendance rate; never the desk's notes or corrections."""
    seen = attendance.member_visits(session, gym_id, member_id, limit=30)
    keep = ("visit_on", "started_at", "ended_at", "minutes")
    visits = [{key: v[key] for key in keep} for v in seen["visits"] if v["is_counted"]]
    return {"visits": visits, "productivity": seen["productivity"]}


# --- The member's side -----------------------------------------------------------------


def own_engagements(session: Session, *, gym_id: UUID, user_id: UUID) -> list[dict[str, Any]]:
    """USR-14: the member's open requests and current trainer, with what they share."""
    rows = list(
        session.scalars(
            select(Engagement)
            .where(Engagement.gym_id == gym_id, Engagement.user_id == user_id, Engagement.status.in_(OPEN))
            .order_by(Engagement.proposed_at.desc())
        )
    )
    trainers = {t.id: t for t in session.scalars(select(Trainer).where(Trainer.id.in_([r.trainer_id for r in rows])))}
    return [{**describe(r), "trainer": profiles.public_view(trainers[r.trainer_id])} for r in rows]


def _own(session: Session, gym_id: UUID, user_id: UUID, engagement_id: UUID) -> Engagement:
    engagement = session.get(Engagement, engagement_id, with_for_update=True)
    if engagement is None or engagement.gym_id != gym_id or engagement.user_id != user_id:
        raise not_found("engagement")
    return engagement


def _record(session: Session, engagement: Engagement, actor_id: UUID | None, action: str) -> None:
    audit.record(
        session,
        gym_id=engagement.gym_id,
        actor_user_id=actor_id,
        action=action,
        entity="engagement",
        entity_id=engagement.id,
        after={"status": engagement.status, "shares": list(engagement.shares)},
    )


def accept(session: Session, *, gym_id: UUID, user_id: UUID, engagement_id: UUID, shares: list[str]) -> Engagement:
    """TRN-3, USR-14: the member accepts and chooses what the trainer may see. Accepting
    again changes nothing. Raises 409 not_open for a request withdrawn or decided, and
    has_trainer while another trainer is active."""
    engagement = _own(session, gym_id, user_id, engagement_id)
    if engagement.status == "active":
        return engagement
    if engagement.status != "proposed":
        raise conflict("not_open", "This request is no longer open.")
    current = session.scalars(
        select(Engagement.id).where(
            Engagement.gym_id == gym_id, Engagement.member_id == engagement.member_id, Engagement.status == "active"
        )
    ).first()
    if current is not None:
        raise conflict("has_trainer", "You already have a trainer. End that first.")
    engagement.status, engagement.accepted_at = "active", clock.now()
    engagement.shares = rules.clean_shares(shares)
    engagement.version += 1
    try:
        # The unique index settles two acceptances at the same moment.
        with session.begin_nested():
            session.flush()
    except IntegrityError as exc:
        raise conflict("has_trainer", "You already have a trainer. End that first.") from exc
    _record(session, engagement, user_id, "engagement.accepted")
    return engagement


def decline(session: Session, *, gym_id: UUID, user_id: UUID, engagement_id: UUID) -> Engagement:
    """The member says no; declining again changes nothing. Raises 409 not_open."""
    engagement = _own(session, gym_id, user_id, engagement_id)
    if engagement.status == "declined":
        return engagement
    if engagement.status != "proposed":
        raise conflict("not_open", "This request is no longer open.")
    engagement.status, engagement.ended_at = "declined", clock.now()
    engagement.version += 1
    _record(session, engagement, user_id, "engagement.declined")
    return engagement


def set_shares(session: Session, *, gym_id: UUID, user_id: UUID, engagement_id: UUID, shares: list[str]) -> Engagement:
    """USR-14: the member changes what their trainer can see, at any time; it applies at
    once. Raises 409 not_open unless the engagement is active."""
    engagement = _own(session, gym_id, user_id, engagement_id)
    if engagement.status != "active":
        raise conflict("not_open", "You can change this while the trainer works with you.")
    engagement.shares = rules.clean_shares(shares)
    engagement.version += 1
    _record(session, engagement, user_id, "engagement.shares_changed")
    return engagement


def end(session: Session, *, gym_id: UUID, user_id: UUID, engagement_id: UUID) -> Engagement:
    """The member or the trainer ends the arrangement, or the trainer withdraws a request.
    Past assignments stay in the member's history; the trainer's access ends at once.
    Ending again changes nothing. Raises not_found for anyone else."""
    engagement = session.get(Engagement, engagement_id, with_for_update=True)
    if engagement is None or engagement.gym_id != gym_id:
        raise not_found("engagement")
    if engagement.user_id == user_id:
        reason = "member"
    else:
        trainer = profiles.find_own_trainer(session, gym_id, user_id)
        if trainer is None or trainer.id != engagement.trainer_id:
            raise not_found("engagement")
        reason = "trainer"
    if engagement.status not in OPEN:
        return engagement
    engagement.status, engagement.ended_at, engagement.end_reason = "ended", clock.now(), reason
    engagement.version += 1
    _record(session, engagement, user_id, "engagement.ended")
    return engagement


# --- Leaving -------------------------------------------------------------------------


def trainer_left(
    session: Session, *, gym_id: UUID, actor_id: UUID, trainer_id: UUID, move_to: UUID | None
) -> dict[str, int]:
    """TRN-7: a trainer leaves. Their role and every engagement end at once. With
    `move_to`, each trainee gets a request from that trainer and is told; the member
    accepts and chooses what to share again, because a member must accept a trainer
    before the trainer sees anything (Part A). Raises 409 trainer_left, 422
    move_to_self, 409 new_trainer_not_ready."""
    trainer = profiles.get_trainer(session, gym_id, trainer_id, lock=True)
    if trainer.left_at is not None:
        raise conflict("trainer_left", "This trainer has already left.")
    successor = _successor(session, gym_id, trainer_id, move_to)
    now = clock.now()
    trainer.left_at = now
    trainer.version += 1
    if trainer.user_id is not None:
        gyms.revoke_role(session, gym_id=gym_id, user_id=trainer.user_id, role="trainer")
    rows = list(
        session.scalars(
            select(Engagement).where(Engagement.trainer_id == trainer.id, Engagement.status.in_(OPEN)).with_for_update()
        )
    )
    moved = 0
    for engagement in rows:
        was_active = engagement.status == "active"
        engagement.status, engagement.ended_at, engagement.end_reason = "ended", now, "trainer_left"
        engagement.version += 1
        if successor is not None and was_active and _open_with(session, successor.id, engagement.member_id) is None:
            _ask_for_successor(session, engagement, successor)
            moved += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="trainer.left",
        entity="trainer",
        entity_id=trainer.id,
        after={"ended": len(rows), "moved_to": str(move_to) if move_to else None},
    )
    return {"ended": len(rows), "moved": moved}


def _successor(session: Session, gym_id: UUID, trainer_id: UUID, move_to: UUID | None) -> Trainer | None:
    if move_to is None:
        return None
    if move_to == trainer_id:
        raise AppError("move_to_self", "Choose another trainer.", 422, "move_to")
    successor = profiles.get_trainer(session, gym_id, move_to)
    if profiles.status_of(successor) != "active":
        raise conflict("new_trainer_not_ready", "Choose a trainer who has joined and finished their details.")
    return successor


def _ask_for_successor(session: Session, old: Engagement, successor: Trainer) -> None:
    engagement = Engagement(
        id=new_id(),
        gym_id=old.gym_id,
        trainer_id=successor.id,
        member_id=old.member_id,
        user_id=old.user_id,
        status="proposed",
        shares=[],
        proposed_at=clock.now(),
    )
    session.add(engagement)
    member = members.get_member(session, old.gym_id, old.member_id)
    messages.notify_member(
        session,
        gym_id=old.gym_id,
        member_id=member.id,
        mobile=member.mobile,
        name=member.name,
        template="trainer_request",
        params={"trainer_name": successor.name},
        dedupe_key=f"request:{engagement.id}",
    )


@on_member_left
def _end_on_leaving(session: Session, event: MemberLeft) -> None:
    """USR-8: leaving the gym (or deleting the account) ends the trainer's access at once."""
    session.execute(
        update(Engagement)
        .where(Engagement.gym_id == event.gym_id, Engagement.member_id == event.member_id, Engagement.status.in_(OPEN))
        .values(status="ended", ended_at=clock.now(), end_reason="member_left", version=Engagement.version + 1)
    )
