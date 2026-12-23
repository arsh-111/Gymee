"""Gyms, roles, invitations, staff, gym codes and join requests (GYM-1 to GYM-6, AUTH-5,
USR-2 to USR-6).

Other modules import only this file from gyms.
"""

from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.crypto import decrypt, encrypt
from app.core.db import acting_in_gym, scoped_session, set_scope
from app.core.errors import AppError, not_found
from app.core.ids import new_id
from app.core.mobile import mask_mobile, normalise_mobile
from app.core.outbox import enqueue
from app.core.security import keyed_hash, new_token
from app.core.settings import get_settings
from app.integrations.messaging import OutgoingMessage, get_whatsapp
from app.modules.audit import service as audit
from app.modules.gyms import rules

# Re-exported: other modules import only service.py.
from app.modules.gyms.devices import add_device as add_device
from app.modules.gyms.devices import cancel_device as cancel_device
from app.modules.gyms.devices import describe_device as describe_device
from app.modules.gyms.devices import list_devices as list_devices
from app.modules.gyms.devices import record_device_sync as record_device_sync
from app.modules.gyms.events import InvitationAccepted, publish_invitation_accepted
from app.modules.gyms.joining import CodedGym as CodedGym
from app.modules.gyms.joining import cancel_own_request as cancel_own_request
from app.modules.gyms.joining import create_join_request as create_join_request
from app.modules.gyms.joining import decline_join_request as decline_join_request
from app.modules.gyms.joining import erase_own_requests
from app.modules.gyms.joining import gym_for_code as gym_for_code
from app.modules.gyms.joining import join_code_view as join_code_view
from app.modules.gyms.joining import list_open_requests as list_open_requests
from app.modules.gyms.joining import open_request_to_decide as open_request_to_decide
from app.modules.gyms.joining import own_join_requests as own_join_requests
from app.modules.gyms.joining import record_decision as record_decision
from app.modules.gyms.joining import replace_join_code as replace_join_code
from app.modules.gyms.joining import set_join_code_on as set_join_code_on
from app.modules.gyms.models import Gym, GymRole, Invitation
from app.modules.gyms.setup import OpeningRule as OpeningRule
from app.modules.gyms.setup import opening_rules as opening_rules
from app.modules.gyms.setup import read_gym_settings as read_gym_settings
from app.modules.gyms.setup import record_opening_rule as record_opening_rule
from app.modules.gyms.setup import refresh_setup_status as refresh_setup_status
from app.modules.gyms.setup import require_members_allowed as require_members_allowed
from app.modules.gyms.setup import set_location as set_location
from app.modules.gyms.setup import setup_checklist as setup_checklist
from app.modules.gyms.setup import update_settings as update_settings
from app.modules.identity import service as identity
from app.modules.plans import service as plans

STAFF_ROLES = ("owner", "front_desk")


@dataclass(frozen=True)
class GymRegistration:
    gym_id: UUID
    code: str
    is_new: bool
    invitation_link: str | None


# --- Registration (platform administrator) -------------------------------------


def register_gym(
    session: Session,
    *,
    code: str,
    name: str,
    city: str,
    state: str,
    owner_name: str,
    owner_mobile: str,
    actor_user_id: UUID | None,
) -> GymRegistration:
    """GYM-1, GYM-2, GYM-3: create the gym, its default settings and the owner's
    invitation in the caller's one transaction. A code already in use returns that gym
    and creates nothing."""
    code = code.strip().lower()
    if not rules.is_valid_gym_code(code):
        raise AppError("invalid_gym_code", "Use lower-case letters, numbers and dashes.", 422, "code")
    for field, value in (
        ("name", name),
        ("city", city),
        ("state", state),
        ("owner_name", owner_name),
    ):
        if not value.strip():
            raise AppError("invalid_input", "This field is required.", 422, field)
    mobile = normalise_mobile(owner_mobile, field="owner_mobile")
    existing = session.execute(text("SELECT gym_id_for_code(:c)"), {"c": code}).scalar_one()
    if existing:
        return GymRegistration(gym_id=UUID(str(existing)), code=code, is_new=False, invitation_link=None)

    gym_id = new_id()
    set_scope(session, gym_id=gym_id, user_id=actor_user_id, scope="platform")
    session.add(
        Gym(
            id=gym_id,
            code=code,
            name=name.strip(),
            city=city.strip(),
            state=state.strip(),
            join_code=rules.new_join_code(),
            created_at=clock.now(),
        )
    )
    session.flush()
    with acting_in_gym(session, gym_id):
        record_opening_rule(session, session.get_one(Gym, gym_id))
        plans.create_default_plans(session, gym_id)
    link = create_invitation(
        session,
        gym_id=gym_id,
        mobile=mobile,
        name=owner_name.strip(),
        role="owner",
        created_by=actor_user_id,
    )
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_user_id,
        action="gym.registered",
        entity="gym",
        entity_id=gym_id,
        after={"code": code, "name": name, "city": city, "state": state},
    )
    return GymRegistration(gym_id=gym_id, code=code, is_new=True, invitation_link=link)


def list_gyms_for_platform(session: Session) -> list[dict[str, Any]]:
    rows = session.execute(text("SELECT * FROM platform_gyms()")).mappings().all()
    return [dict(row) for row in rows]


def _set_gym_status(session: Session, gym_id: UUID, actor_user_id: UUID, status: str, reason: str | None) -> Gym:
    set_scope(session, gym_id=gym_id, user_id=actor_user_id, scope="platform")
    gym = session.get(Gym, gym_id, with_for_update=True)
    if gym is None:
        raise not_found("gym")
    before = gym.status
    if status == "suspended":
        gym.status, gym.suspended_at = "suspended", clock.now()
    else:
        gym.status = "active" if gym.setup_completed_at else "setup"
        gym.suspended_at = None
    gym.version += 1
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_user_id,
        action=f"gym.{status}",
        entity="gym",
        entity_id=gym_id,
        before={"status": before},
        after={"status": gym.status},
        reason=reason,
    )
    return gym


def suspend_gym(session: Session, gym_id: UUID, actor_user_id: UUID, reason: str | None) -> Gym:
    """GYM-6: data is kept and the owner can still export it."""
    return _set_gym_status(session, gym_id, actor_user_id, "suspended", reason)


def reactivate_gym(session: Session, gym_id: UUID, actor_user_id: UUID) -> Gym:
    return _set_gym_status(session, gym_id, actor_user_id, "active", None)


def resend_owner_invitation(session: Session, gym_id: UUID, actor_user_id: UUID | None) -> str:
    """GYM-4: send the owner's invitation again; the old link stops working."""
    set_scope(session, gym_id=gym_id, user_id=actor_user_id, scope="platform")
    last = session.scalars(
        select(Invitation)
        .where(Invitation.gym_id == gym_id, Invitation.role == "owner")
        .order_by(Invitation.created_at.desc())
        .limit(1)
    ).first()
    if last is None:
        raise not_found("invitation")
    if last.used_at is not None:
        raise AppError("invitation_used", "The owner has already accepted.", 409)
    return create_invitation(
        session,
        gym_id=gym_id,
        mobile=last.mobile,
        name=last.name,
        role="owner",
        created_by=actor_user_id,
    )


# --- Invitations ----------------------------------------------------------------


def create_invitation(
    session: Session,
    *,
    gym_id: UUID,
    mobile: str,
    name: str,
    role: str,
    created_by: UUID | None,
    subject_id: UUID | None = None,
    template: str | None = None,
) -> str:
    """Create a one-use invitation that expires in 72 hours (GYM-4), cancel earlier open
    ones for the same person and role, and queue the WhatsApp message. Returns the link."""
    now = clock.now()
    session.execute(
        update(Invitation)
        .where(
            Invitation.gym_id == gym_id,
            Invitation.mobile == mobile,
            Invitation.role == role,
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    token = new_token()
    invitation_id = new_id()
    session.add(
        Invitation(
            id=invitation_id,
            gym_id=gym_id,
            mobile=mobile,
            name=name,
            role=role,
            token_hash=keyed_hash(token),
            subject_id=subject_id,
            expires_at=now + timedelta(hours=rules.INVITATION_HOURS),
            created_by=created_by,
            created_at=now,
        )
    )
    link = rules.invitation_link(get_settings().APP_BASE_URL, token)
    chosen = template or ("member_invitation" if role == "member" else "staff_invitation")
    enqueue(
        session,
        "gyms.send_invitation",
        {"invitation_id": str(invitation_id), "link": encrypt(link), "template": chosen},
        gym_id=gym_id,
    )
    return link


def send_invitation_job(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    """Worker job: send one invitation. Repeating it sends the same link again."""
    assert gym_id is not None
    link = decrypt(payload["link"])
    if link is None:
        raise ValueError("invitation link could not be decrypted")
    with scoped_session(gym_id=gym_id) as session:
        invitation = session.get(Invitation, UUID(payload["invitation_id"]))
        gym = session.get(Gym, gym_id)
        if invitation is None or gym is None or invitation.revoked_at or invitation.used_at:
            return
        message = OutgoingMessage(
            invitation.mobile,
            payload["template"],
            {
                "name": invitation.name,
                "gym_name": gym.name,
                "app_name": get_settings().APP_NAME,
                "link": link,
            },
        )
    result = get_whatsapp().send(message)
    if result.status == "failed":
        raise RuntimeError(f"invitation not sent: {result.error}")


def _open_invitation(session: Session, token: str) -> tuple[Invitation, Gym]:
    token_hash = keyed_hash(token)
    gym_id = session.execute(text("SELECT invitation_gym_id(:h)"), {"h": token_hash}).scalar_one()
    if not gym_id:
        raise not_found("invitation")
    set_scope(session, gym_id=UUID(str(gym_id)))
    invitation = session.scalars(select(Invitation).where(Invitation.token_hash == token_hash)).one()
    gym = session.get(Gym, invitation.gym_id)
    assert gym is not None
    return invitation, gym


def _invitation_state(invitation: Invitation) -> str:
    if invitation.used_at:
        return "used"
    if invitation.declined_at:
        return "declined"
    if invitation.revoked_at or invitation.expires_at <= clock.now():
        return "expired"
    return "valid"


def describe_invitation(session: Session, token: str) -> dict[str, Any]:
    """What the invitation page shows before the person proves the number is theirs."""
    invitation, gym = _open_invitation(session, token)
    return {
        "gym_name": gym.name,
        "gym_city": gym.city,
        "role": invitation.role,
        "name": invitation.name,
        "mobile_masked": mask_mobile(invitation.mobile),
        "state": _invitation_state(invitation),
        "needs_password": invitation.role in STAFF_ROLES,
    }


def send_invitation_code(session: Session, token: str, client_ip: str) -> None:
    invitation, _ = _open_invitation(session, token)
    if _invitation_state(invitation) != "valid":
        raise AppError("invitation_expired", "This invitation has expired. Ask for a new one.", 410)
    identity.request_code(session, invitation.mobile, "invitation", client_ip)


def decline_invitation(session: Session, token: str) -> None:
    """Edge case "staff type the wrong mobile number": whoever got the link says no. The
    link was sent only to that number, so it is proof enough. Staff see it in the audit
    log and correct the number. Repeating it changes nothing."""
    invitation, gym = _open_invitation(session, token)
    if _invitation_state(invitation) != "valid":
        return
    invitation.declined_at = clock.now()
    audit.record(
        session,
        gym_id=gym.id,
        actor_user_id=None,
        action="invitation.declined",
        entity="invitation",
        entity_id=invitation.id,
        after={"role": invitation.role, "subject_id": str(invitation.subject_id) if invitation.subject_id else None},
    )


def accept_invitation(session: Session, token: str, code: str, password: str | None) -> UUID:
    """Prove the number, then join the gym with the invited role (GYM-4, USR-2, TRN-9).

    Works once. Staff choose a password here (AUTH-2). Raises 410 when expired or used.
    """
    invitation, gym = _open_invitation(session, token)
    state = _invitation_state(invitation)
    if state == "used":
        raise AppError("invitation_used", "This invitation has already been used.", 410)
    if state == "declined":
        raise AppError("invitation_declined", "This invitation was declined.", 410)
    if state == "expired":
        raise AppError("invitation_expired", "This invitation has expired. Ask for a new one.", 410)
    is_staff = invitation.role in STAFF_ROLES
    user_id = identity.find_user_id(session, invitation.mobile)
    needs_password = is_staff and (user_id is None or not identity.get_user(session, user_id).password_hash)
    if needs_password and not password:
        raise AppError("password_required", "Choose a password.", 422, "password")
    identity.check_code(invitation.mobile, "invitation", code)

    if user_id is None:
        user_id = identity.create_user(session, mobile=invitation.mobile, name=invitation.name)
    if is_staff and password:
        identity.set_password(session, user_id, password)
    set_scope(session, gym_id=gym.id, user_id=user_id)
    grant_role(
        session,
        gym_id=gym.id,
        user_id=user_id,
        role=invitation.role,
        name=invitation.name,
        mobile=invitation.mobile,
    )
    invitation.used_at = clock.now()
    audit.record(
        session,
        gym_id=gym.id,
        actor_user_id=user_id,
        action="invitation.accepted",
        entity="invitation",
        entity_id=invitation.id,
        after={"role": invitation.role},
    )
    publish_invitation_accepted(
        session,
        InvitationAccepted(gym_id=gym.id, user_id=user_id, role=invitation.role, subject_id=invitation.subject_id),
    )
    return user_id


# --- Roles ----------------------------------------------------------------------


def grant_role(session: Session, *, gym_id: UUID, user_id: UUID, role: str, name: str, mobile: str) -> None:
    """Give a person a role in the current gym. Idempotent."""
    existing = session.scalars(
        select(GymRole).where(
            GymRole.gym_id == gym_id,
            GymRole.user_id == user_id,
            GymRole.role == role,
            GymRole.revoked_at.is_(None),
        )
    ).first()
    if existing:
        return
    session.add(
        GymRole(
            id=new_id(),
            gym_id=gym_id,
            user_id=user_id,
            role=role,
            display_name=name,
            mobile=mobile,
            created_at=clock.now(),
        )
    )
    session.flush()


def revoke_role(session: Session, *, gym_id: UUID, user_id: UUID, role: str) -> None:
    session.execute(
        update(GymRole)
        .where(
            GymRole.gym_id == gym_id,
            GymRole.user_id == user_id,
            GymRole.role == role,
            GymRole.revoked_at.is_(None),
        )
        .values(revoked_at=clock.now())
    )


def holds_role(session: Session, gym_id: UUID, user_id: UUID, role: str) -> bool:
    """USR-7: whether the person holds this role in the gym now. Works in the person's own
    scope, since everyone can read their own roles."""
    return (
        session.scalars(
            select(GymRole.id).where(
                GymRole.gym_id == gym_id,
                GymRole.user_id == user_id,
                GymRole.role == role,
                GymRole.revoked_at.is_(None),
            )
        ).first()
        is not None
    )


def member_gym_ids(session: Session, user_id: UUID) -> list[UUID]:
    """Every gym where the person is or was a member, for erasing their details there."""
    return list(
        session.scalars(select(GymRole.gym_id).where(GymRole.user_id == user_id, GymRole.role == "member").distinct())
    )


def gyms_for_user(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    """Every gym the person belongs to, with their roles there (for switching gyms)."""
    rows = (
        session.execute(
            text(
                "SELECT g.id, g.name, g.code, g.city, g.status, array_agg(r.role ORDER BY r.role) AS roles"
                " FROM gym_roles r JOIN gyms g ON g.id = r.gym_id"
                " WHERE r.user_id = :uid AND r.revoked_at IS NULL"
                " GROUP BY g.id, g.name, g.code, g.city, g.status ORDER BY min(r.created_at)"
            ),
            {"uid": user_id},
        )
        .mappings()
        .all()
    )
    return [
        {
            "gym_id": r["id"],
            "name": r["name"],
            "code": r["code"],
            "city": r["city"],
            "status": r["status"],
            "roles": list(r["roles"]),
        }
        for r in rows
    ]


def get_gym(session: Session, gym_id: UUID) -> Gym:
    gym = session.get(Gym, gym_id)
    if gym is None:
        raise not_found("gym")
    return gym


# --- Staff ----------------------------------------------------------------------


def list_staff(session: Session, gym_id: UUID) -> dict[str, list[dict[str, Any]]]:
    roles = session.scalars(
        select(GymRole)
        .where(GymRole.gym_id == gym_id, GymRole.role.in_(STAFF_ROLES), GymRole.revoked_at.is_(None))
        .order_by(GymRole.created_at)
    ).all()
    pending = session.scalars(
        select(Invitation).where(
            Invitation.gym_id == gym_id,
            Invitation.role.in_(STAFF_ROLES),
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
    ).all()
    holders = {(r.mobile, r.role) for r in roles}
    # An invitation for someone who already holds that role is finished business.
    pending = [i for i in pending if (i.mobile, i.role) not in holders]
    return {
        "staff": [
            {
                "role_id": r.id,
                "user_id": r.user_id,
                "name": r.display_name,
                "mobile": r.mobile,
                "role": r.role,
                "since": r.created_at,
            }
            for r in roles
        ],
        "invited": [
            {
                "invitation_id": i.id,
                "name": i.name,
                "mobile": i.mobile,
                "role": i.role,
                "expires_at": i.expires_at,
                "is_expired": i.expires_at <= clock.now(),
            }
            for i in pending
        ],
    }


def invite_staff(session: Session, *, gym_id: UUID, actor_user_id: UUID, name: str, raw_mobile: str) -> str:
    """Owner adds a front desk person by name and number."""
    if not name.strip():
        raise AppError("invalid_input", "Enter a name.", 422, "name")
    mobile = normalise_mobile(raw_mobile)
    link = create_invitation(
        session,
        gym_id=gym_id,
        mobile=mobile,
        name=name.strip(),
        role="front_desk",
        created_by=actor_user_id,
    )
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_user_id,
        action="staff.invited",
        entity="staff",
        entity_id=None,
        after={"name": name.strip(), "role": "front_desk"},
    )
    return link


def _staff_role(session: Session, gym_id: UUID, role_id: UUID) -> GymRole:
    role = session.get(GymRole, role_id)
    if role is None or role.gym_id != gym_id or role.role not in STAFF_ROLES:
        raise not_found("staff member")
    return role


def remove_staff(session: Session, *, gym_id: UUID, actor_user_id: UUID, role_id: UUID) -> None:
    """A staff member leaves: access ends at once; their past entries keep their name."""
    role = _staff_role(session, gym_id, role_id)
    if role.role == "owner":
        raise AppError("cannot_remove_owner", "The owner cannot be removed here.", 409)
    if role.revoked_at is None:
        role.revoked_at = clock.now()
    identity.end_all_sessions_for_staff(session, role.user_id, gym_id)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_user_id,
        action="staff.removed",
        entity="staff",
        entity_id=role.id,
        before={"name": role.display_name, "role": role.role},
    )


def sign_out_staff(session: Session, *, gym_id: UUID, actor_user_id: UUID, role_id: UUID) -> int:
    """AUTH-5: end every session of one staff member."""
    role = _staff_role(session, gym_id, role_id)
    count = identity.end_all_sessions_for_staff(session, role.user_id, gym_id)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_user_id,
        action="staff.signed_out",
        entity="staff",
        entity_id=role.id,
        after={"sessions_ended": count},
    )
    return count


# --- The person's data (USR-15) -------------------------------------------------------


@identity.privacy.exports("gyms")
def _export_gyms(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    return [{"name": g["name"], "city": g["city"], "roles": g["roles"]} for g in gyms_for_user(session, user_id)]


@identity.privacy.exports("join_requests")
def _export_join_requests(session: Session, user_id: UUID) -> list[dict[str, Any]]:
    return [
        {k: r[k] for k in ("gym_name", "gym_city", "status", "created_at", "decided_at")}
        for r in own_join_requests(session)
    ]


@identity.privacy.blocks_deletion
def _refuse_while_running_a_gym(session: Session, user_id: UUID) -> None:
    """An owner, front desk person or trainer hands over before deleting the account."""
    held = session.scalars(
        select(GymRole.role).where(GymRole.user_id == user_id, GymRole.role != "member", GymRole.revoked_at.is_(None))
    ).first()
    if held is not None:
        raise AppError("has_gym_roles", "Hand over your gym role before deleting your account.", 409)


identity.privacy.erases(erase_own_requests)
