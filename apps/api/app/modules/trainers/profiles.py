"""Trainer profiles (TRN-1, TRN-9): the owner adds a trainer, the invitation links their
account, and the trainer completes the rest before taking trainees."""

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, conflict, not_found
from app.core.ids import new_id
from app.core.mobile import normalise_mobile
from app.integrations.storage import get_storage
from app.integrations.storage.images import clean_photo
from app.modules.audit import service as audit
from app.modules.gyms import service as gyms
from app.modules.gyms.events import InvitationAccepted, on_invitation_accepted
from app.modules.trainers import rules
from app.modules.trainers.models import Engagement, Trainer

# What the trainer fills in (Part A "Trainer"); the owner's fields are set when adding.
PROFILE_FIELDS = (
    "introduction",
    "experience_years",
    "languages",
    "available_hours",
    "gender",
    "emergency_name",
    "emergency_mobile",
    "certificates",
    "fee_paise",
    "fee_months",
    "upi_id",
)


def get_trainer(session: Session, gym_id: UUID, trainer_id: UUID, *, lock: bool = False) -> Trainer:
    trainer = session.get(Trainer, trainer_id, with_for_update=lock)
    if trainer is None or trainer.gym_id != gym_id:
        raise not_found("trainer")
    return trainer


def find_own_trainer(session: Session, gym_id: UUID, user_id: UUID, *, lock: bool = False) -> Trainer | None:
    query = select(Trainer).where(Trainer.gym_id == gym_id, Trainer.user_id == user_id, Trainer.left_at.is_(None))
    return session.scalars(query.with_for_update() if lock else query).first()


def own_trainer(session: Session, gym_id: UUID, user_id: UUID, *, lock: bool = False) -> Trainer:
    """The signed-in trainer's record in this gym. Raises not_found if they have none."""
    trainer = find_own_trainer(session, gym_id, user_id, lock=lock)
    if trainer is None:
        raise not_found("trainer")
    return trainer


def _facts(trainer: Trainer) -> rules.ProfileFacts:
    return rules.ProfileFacts(
        trainer.photo_key,
        trainer.experience_years,
        list(trainer.languages),
        trainer.available_hours,
        trainer.emergency_name,
        trainer.emergency_mobile,
    )


def missing_fields(trainer: Trainer) -> list[str]:
    return rules.missing_profile_fields(_facts(trainer))


def status_of(trainer: Trainer) -> str:
    if trainer.left_at is not None:
        return "left"
    if trainer.user_id is None:
        return "invited"
    return "profile_incomplete" if missing_fields(trainer) else "active"


def photo_link(trainer: Trainer) -> str | None:
    return get_storage().link(trainer.photo_key) if trainer.photo_key else None


def public_view(trainer: Trainer) -> dict[str, Any]:
    """What a member sees of a trainer: never the trainer's numbers or emergency contact."""
    return {
        "id": trainer.id,
        "name": trainer.name,
        "speciality": trainer.speciality,
        "photo_url": photo_link(trainer),
        "introduction": trainer.introduction,
        "experience_years": trainer.experience_years,
        "languages": list(trainer.languages),
        "available_hours": trainer.available_hours,
        "gender": trainer.gender,
        "certificates": list(trainer.certificates),
    }


def describe(trainer: Trainer, trainees: int = 0) -> dict[str, Any]:
    """The full record, for the owner and the trainer themselves."""
    return {
        **public_view(trainer),
        "mobile": trainer.mobile,
        "joined_on": trainer.joined_on,
        "pay_arrangement": trainer.pay_arrangement,
        "fixed_monthly_paise": trainer.fixed_monthly_paise,
        "share_percent": trainer.share_percent,
        "fee_paise": trainer.fee_paise,
        "fee_months": trainer.fee_months,
        "upi_id": trainer.upi_id,
        "status": status_of(trainer),
        "missing": missing_fields(trainer),
        "emergency_name": trainer.emergency_name,
        "emergency_mobile": trainer.emergency_mobile,
        "trainees": trainees,
        "version": trainer.version,
    }


def _active_counts(session: Session, gym_id: UUID) -> dict[UUID, int]:
    rows = session.execute(
        select(Engagement.trainer_id, func.count())
        .where(Engagement.gym_id == gym_id, Engagement.status == "active")
        .group_by(Engagement.trainer_id)
    )
    return {trainer_id: count for trainer_id, count in rows}


def list_trainers(session: Session, gym_id: UUID) -> list[dict[str, Any]]:
    """TRN-1: the gym's trainers, current first, with how many trainees each has."""
    counts = _active_counts(session, gym_id)
    rows = session.scalars(
        select(Trainer).where(Trainer.gym_id == gym_id).order_by(Trainer.left_at.is_not(None), Trainer.name)
    )
    return [describe(t, counts.get(t.id, 0)) for t in rows]


def add_trainer(
    session: Session, *, gym_id: UUID, actor_id: UUID, name: str, mobile: str, speciality: str, joined_on: date
) -> tuple[Trainer, str]:
    """TRN-1: the owner adds a trainer and the invitation goes out on WhatsApp (TRN-9).
    Returns the trainer and the link. Raises 409 trainer_exists for a number already
    on the gym's current trainers, 422 invalid_mobile."""
    mobile = normalise_mobile(mobile)
    taken = session.scalars(
        select(Trainer.id).where(Trainer.gym_id == gym_id, Trainer.mobile == mobile, Trainer.left_at.is_(None))
    ).first()
    if taken is not None:
        raise conflict("trainer_exists", "This number is already one of the gym's trainers.")
    trainer = Trainer(
        id=new_id(),
        gym_id=gym_id,
        name=name.strip(),
        mobile=mobile,
        speciality=speciality.strip(),
        joined_on=joined_on,
        languages=[],
        certificates=[],
        created_by=actor_id,
    )
    session.add(trainer)
    session.flush()
    link = _invite(session, trainer, actor_id)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="trainer.added",
        entity="trainer",
        entity_id=trainer.id,
        after={"name": trainer.name, "speciality": trainer.speciality, "joined_on": joined_on.isoformat()},
    )
    return trainer, link


def _invite(session: Session, trainer: Trainer, actor_id: UUID) -> str:
    return gyms.create_invitation(
        session,
        gym_id=trainer.gym_id,
        mobile=trainer.mobile,
        name=trainer.name,
        role="trainer",
        created_by=actor_id,
        subject_id=trainer.id,
    )


def resend_invitation(session: Session, *, gym_id: UUID, actor_id: UUID, trainer_id: UUID) -> str:
    """A new link for a trainer who has not joined yet; the old one stops working.
    Raises 409 already_joined or trainer_left."""
    trainer = get_trainer(session, gym_id, trainer_id)
    if trainer.left_at is not None:
        raise conflict("trainer_left", "This trainer has left the gym.")
    if trainer.user_id is not None:
        raise conflict("already_joined", "This trainer has already joined.")
    return _invite(session, trainer, actor_id)


@on_invitation_accepted("trainer")
def _link_account(session: Session, event: InvitationAccepted) -> None:
    """TRN-9: accepting links the account; the trainer completes the profile next. A
    trainer marked as left before accepting gets no access."""
    if event.subject_id is None:
        return
    trainer = session.get(Trainer, event.subject_id)
    if trainer is None or trainer.gym_id != event.gym_id:
        return
    if trainer.left_at is not None:
        gyms.revoke_role(session, gym_id=event.gym_id, user_id=event.user_id, role="trainer")
        return
    trainer.user_id = event.user_id
    trainer.version += 1


def _mark_complete(trainer: Trainer) -> None:
    if trainer.profile_completed_at is None and not missing_fields(trainer):
        trainer.profile_completed_at = clock.now()


def save_own_profile(
    session: Session, *, gym_id: UUID, user_id: UUID, version: int, changes: dict[str, Any]
) -> Trainer:
    """TRN-9: the trainer fills in their own details. Raises 409 stale when the record
    changed since it was read, 422 invalid_mobile for the emergency number and
    invalid_upi_id for a UPI ID that is not one (TRN-5)."""
    trainer = own_trainer(session, gym_id, user_id, lock=True)
    if version != trainer.version:
        raise conflict("stale_version", "These details changed since you opened them.", {"current": describe(trainer)})
    if changes.get("upi_id"):
        changes["upi_id"] = changes["upi_id"].strip()
        if not rules.is_upi_id(changes["upi_id"]):
            raise AppError("invalid_upi_id", "Enter a UPI ID such as name@bank.", 422, "upi_id")
    if changes.get("emergency_mobile"):
        changes["emergency_mobile"] = normalise_mobile(changes["emergency_mobile"], "emergency_mobile")
    for field in PROFILE_FIELDS:
        if field in changes:
            setattr(trainer, field, changes[field])
    _mark_complete(trainer)
    trainer.version += 1
    return trainer


def set_own_photo(session: Session, *, gym_id: UUID, user_id: UUID, data: bytes) -> Trainer:
    """The trainer's profile photo, required before taking trainees (Part A "Trainer").
    Raises 422 for a file that is not a usable photo."""
    trainer = own_trainer(session, gym_id, user_id, lock=True)
    key = f"gyms/{gym_id}/trainers/{trainer.id}/{new_id()}.jpg"
    get_storage().put(key, clean_photo(data), "image/jpeg")
    trainer.photo_key = key
    _mark_complete(trainer)
    trainer.version += 1
    return trainer


def require_ready(trainer: Trainer) -> None:
    """TRN-9: a trainer takes trainees only with a complete profile."""
    if missing_fields(trainer):
        raise AppError(
            "trainer_profile_incomplete",
            "Finish your details before taking trainees.",
            409,
            details={"missing": missing_fields(trainer)},
        )
