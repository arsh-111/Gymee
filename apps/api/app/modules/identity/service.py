"""Accounts, one-time codes, passwords, sessions, consents, and a person's data download
and deletion (AUTH-1 to AUTH-5, USR-1, USR-9, USR-15).

Other modules import only this file from identity.
"""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.core.clock import clock
from app.core.crypto import decrypt, encrypt
from app.core.db import acting_as_user, scoped_session, set_scope
from app.core.errors import AppError
from app.core.ids import new_id
from app.core.mobile import normalise_mobile
from app.core.outbox import enqueue
from app.core.security import (
    constant_time_equal,
    hash_password,
    issue_access_token,
    keyed_hash,
    new_otp_code,
    new_token,
    refresh_expiry,
    verify_password,
)
from app.core.settings import get_settings
from app.integrations.messaging import OutgoingMessage, get_sms, get_whatsapp

# Re-exported: other modules register their part of the data download and deletion here.
from app.modules.identity import privacy as privacy
from app.modules.identity import rules
from app.modules.identity.models import Consent, OtpCode, TrustedDevice, User, UserSession

# Re-exported: other modules import only service.py.
from app.modules.identity.rules import is_minor as is_minor

CODE_PURPOSES = ("login", "signup", "second_factor", "invitation", "password_reset", "delete_account")


@dataclass(frozen=True)
class Tokens:
    access: str
    refresh: str
    session_id: UUID


@dataclass(frozen=True)
class PasswordLoginOutcome:
    user_id: UUID | None
    needs_second_factor: bool


# --- One-time codes -------------------------------------------------------------


def _code_hash(mobile: str, purpose: str, code: str) -> str:
    return keyed_hash(f"{mobile}:{purpose}:{code}")


def request_code(
    session: Session, raw_mobile: str, purpose: str, client_ip: str, date_of_birth: date | None = None
) -> str:
    """Create a one-time code and queue it for WhatsApp. Returns the normalised mobile.

    Raises 429 after CODE_REQUESTS_PER_NUMBER requests for a number in 15 minutes, or
    CODE_REQUESTS_PER_ADDRESS from one address in an hour (B11), and 422 too_young for a
    birth date that cannot have an account. Never says whether the number has one.
    """
    if date_of_birth is not None:
        require_old_enough(date_of_birth)
    if purpose not in CODE_PURPOSES:
        raise AppError("invalid_input", "Unknown code purpose.", 422, field="purpose")
    mobile = normalise_mobile(raw_mobile)
    settings = get_settings()
    rate_limit.hit("code_mobile", mobile, settings.CODE_REQUESTS_PER_NUMBER, timedelta(minutes=15))
    rate_limit.hit("code_ip", client_ip, settings.CODE_REQUESTS_PER_ADDRESS, timedelta(hours=1))
    code = new_otp_code()
    now = clock.now()
    session.add(
        OtpCode(
            id=new_id(),
            mobile_hash=keyed_hash(mobile),
            purpose=purpose,
            code_hash=_code_hash(mobile, purpose, code),
            expires_at=now + timedelta(seconds=rules.CODE_LIFETIME_SECONDS),
            created_at=now,
        )
    )
    queue_message(session, mobile, "login_code", {"code": code, "app_name": settings.APP_NAME})
    return mobile


def queue_message(session: Session, mobile: str, template: str, params: dict[str, str]) -> None:
    """Queue a message that belongs to no gym: a code, or a parent's link. The number and the
    details wait in the queue encrypted; they are never stored in readable form."""
    payload = {"to": encrypt(mobile), "template": template, "params": encrypt(json.dumps(params))}
    enqueue(session, "identity.send_message", payload, gym_id=None)


def check_code(mobile: str, purpose: str, code: str) -> None:
    """Accept the latest code for this number once, or raise.

    Runs in its own transaction so a wrong try is counted even though the request
    then fails (AUTH-4: lock after 5 wrong tries).
    """
    failure: AppError | None = None
    with scoped_session() as session:
        row = session.scalars(
            select(OtpCode)
            .where(OtpCode.mobile_hash == keyed_hash(mobile), OtpCode.purpose == purpose)
            .order_by(OtpCode.created_at.desc())
            .limit(1)
            .with_for_update()
        ).first()
        if row is None or row.consumed_at is not None or row.expires_at <= clock.now():
            failure = AppError("code_expired", "This code has expired. Ask for a new one.", 400, "code")
        elif row.attempts >= rules.MAX_CODE_ATTEMPTS:
            failure = AppError("too_many_attempts", "Too many wrong codes. Ask for a new one.", 429, "code")
        elif not constant_time_equal(row.code_hash, _code_hash(mobile, purpose, code.strip())):
            row.attempts += 1
            failure = AppError("wrong_code", "That code is not right. Check it and try again.", 400, "code")
        else:
            row.consumed_at = clock.now()
    if failure:
        raise failure


def send_message_job(payload: dict[str, Any]) -> None:
    """Worker job: send a queued message. Safe to repeat; a code or link sent twice is harmless."""
    mobile, params = decrypt(payload["to"]), decrypt(payload["params"])
    if mobile is None or params is None:
        raise ValueError("queued message could not be decrypted")
    message = OutgoingMessage(mobile, payload["template"], json.loads(params))
    result = get_whatsapp().send(message)
    if result.status == "failed" and get_settings().FEATURE_SMS_FALLBACK:
        # MSG-6: at once, as the code lasts 5 minutes. A failure WhatsApp reports later
        # gets no SMS (the code is not kept); the person asks for a new code.
        result = get_sms().send(message)
    if result.status == "failed":
        raise RuntimeError(f"message not sent: {result.error}")


# --- Accounts -------------------------------------------------------------------


def find_user_id(session: Session, mobile: str) -> UUID | None:
    """Cross-account lookup through the named database function (B4)."""
    value = session.execute(text("SELECT user_id_for_mobile(:m)"), {"m": mobile}).scalar_one()
    return UUID(str(value)) if value else None


def get_user(session: Session, user_id: UUID) -> User:
    """Read an account. Only for the signed-in person, or one who has just proved the
    number is theirs. The transaction's scope is unchanged afterwards."""
    with acting_as_user(session, user_id):
        user = session.get(User, user_id)
    if user is None:
        raise AppError("not_found", "Account not found.", 404)
    return user


def _current_gym(session: Session) -> UUID | None:
    value = session.execute(text("SELECT app_gym_id()")).scalar_one()
    return UUID(str(value)) if value else None


def create_user(
    session: Session,
    *,
    mobile: str,
    name: str,
    date_of_birth: date | None = None,
    password: str | None = None,
) -> UUID:
    """Create an account (USR-1). Raises 409 if the number already has one."""
    if find_user_id(session, mobile):
        raise AppError("account_exists", "This number already has an account.", 409, "mobile")
    user_id = new_id()
    gym_id = _current_gym(session)
    set_scope(session, user_id=user_id, gym_id=gym_id)
    session.add(
        User(
            id=user_id,
            mobile=mobile,
            name=name.strip(),
            date_of_birth=date_of_birth,
            password_hash=hash_password(password) if password else None,
            created_at=clock.now(),
        )
    )
    session.flush()
    return user_id


def record_consent(session: Session, user_id: UUID, purpose: str, parent: tuple[str, str] | None = None) -> None:
    """Store consent for one purpose with the notice version (B11), and the name and number
    of the parent who gave it. Idempotent."""
    if purpose not in rules.CONSENT_PURPOSES:
        raise AppError("invalid_input", "Unknown consent purpose.", 422, "purpose")
    existing = session.scalars(
        select(Consent).where(Consent.user_id == user_id, Consent.purpose == purpose, Consent.withdrawn_at.is_(None))
    ).first()
    if existing:
        return
    session.add(
        Consent(
            id=new_id(),
            user_id=user_id,
            purpose=purpose,
            notice_version=rules.NOTICE_VERSION,
            given_at=clock.now(),
            given_by_parent_name=parent[0] if parent else None,
            given_by_parent_mobile=parent[1] if parent else None,
        )
    )


def withdraw_consent(session: Session, user_id: UUID, purpose: str) -> None:
    session.execute(
        update(Consent)
        .where(Consent.user_id == user_id, Consent.purpose == purpose, Consent.withdrawn_at.is_(None))
        .values(withdrawn_at=clock.now())
    )


def set_location_consent(session: Session, user_id: UUID, is_given: bool) -> None:
    """ATT-16, B11: location consent is asked for on its own and can be withdrawn at any
    time. Raises location_needs_adult for an account under 18."""
    if is_given:
        birth = get_user(session, user_id).date_of_birth
        if rules.is_minor(birth, clock.now().date()):
            raise AppError("location_needs_adult", "Location check-in is for members aged 18 or over.", 422)
        record_consent(session, user_id, "location")
    else:
        withdraw_consent(session, user_id, "location")


def active_consents(session: Session, user_id: UUID) -> set[str]:
    return set(
        session.scalars(select(Consent.purpose).where(Consent.user_id == user_id, Consent.withdrawn_at.is_(None)))
    )


def has_staff_role(session: Session, user_id: UUID) -> bool:
    return bool(session.execute(text("SELECT user_has_staff_role(:u)"), {"u": user_id}).scalar_one())


def require_old_enough(date_of_birth: date) -> None:
    """MIN_ACCOUNT_AGE: nobody younger has an account, with or without a parent."""
    if rules.age_on(date_of_birth, clock.now().date()) < get_settings().MIN_ACCOUNT_AGE:
        raise AppError("too_young", "You cannot have an account yet.", 422, "date_of_birth")


def sign_up(
    session: Session,
    *,
    raw_mobile: str,
    code: str,
    name: str,
    date_of_birth: date,
    accepted_notice: bool,
    raw_parent_mobile: str | None,
    allow_promotions: bool,
) -> UUID | None:
    """USR-9: a free account for anyone old enough (MIN_ACCOUNT_AGE). Under 18, a parent is
    asked on their own phone instead, nothing typed here is kept until they agree, and None is
    returned (B11).

    If the number already has an account, the person is simply signed in (USR-1).
    """
    mobile = normalise_mobile(raw_mobile)
    if not accepted_notice:
        raise AppError("consent_required", "Please read and accept the privacy notice.", 422, "accepted_notice")
    require_old_enough(date_of_birth)
    is_minor = rules.is_minor(date_of_birth, clock.now().date())
    parent_mobile = parents_number(raw_parent_mobile, mobile) if is_minor else None
    if not name.strip():
        raise AppError("invalid_input", "Enter your name.", 422, "name")
    check_code(mobile, "signup", code)
    existing = find_user_id(session, mobile)
    if existing:
        if has_staff_role(session, existing):
            # AUTH-2: a code alone must not sign in an owner or front desk, here either.
            raise AppError("password_required", "Sign in with your password.", 403, "mobile")
        return existing
    if parent_mobile:
        ask_parent(
            session, child_name=name, child_mobile=mobile, date_of_birth=date_of_birth, parent_mobile=parent_mobile
        )
        return None
    user_id = create_user(session, mobile=mobile, name=name, date_of_birth=date_of_birth)
    record_consent(session, user_id, "privacy_notice")
    if allow_promotions:
        record_consent(session, user_id, "promotional_messages")
    return user_id


def login_with_code(session: Session, raw_mobile: str, code: str) -> UUID:
    """AUTH-1: members, trainers and personal accounts sign in with a one-time code."""
    mobile = normalise_mobile(raw_mobile)
    check_code(mobile, "login", code)
    user_id = find_user_id(session, mobile)
    if user_id is None:
        raise AppError("account_not_found", "No account uses this number yet.", 404, "mobile")
    if has_staff_role(session, user_id):
        # AUTH-2: owners and front desk must use their password.
        raise AppError("password_required", "Sign in with your password.", 403, "mobile")
    return user_id


def login_with_password(
    session: Session, raw_mobile: str, password: str, device_token: str | None, client_ip: str
) -> PasswordLoginOutcome:
    """AUTH-2: password, plus a one-time code when the device is new."""
    mobile = normalise_mobile(raw_mobile)
    settings = get_settings()
    rate_limit.hit("password", mobile, settings.PASSWORD_TRIES_PER_NUMBER, timedelta(minutes=15))
    rate_limit.hit("password_ip", client_ip, settings.PASSWORD_TRIES_PER_ADDRESS, timedelta(hours=1))
    user_id = find_user_id(session, mobile)
    password_hash = get_user(session, user_id).password_hash if user_id else None
    # Checked before looking at user_id: an unknown number must cost the same hashing time
    # as a wrong password, or how fast the answer comes would tell which numbers have accounts.
    is_right = verify_password(password_hash, password)
    if user_id is None or not is_right:
        raise AppError("invalid_login", "Mobile number or password is not right.", 401)
    rate_limit.clear("password", mobile)
    if device_token and _is_trusted(session, user_id, device_token):
        return PasswordLoginOutcome(user_id=user_id, needs_second_factor=False)
    request_code(session, mobile, "second_factor", client_ip)
    return PasswordLoginOutcome(user_id=None, needs_second_factor=True)


def complete_second_factor(session: Session, raw_mobile: str, code: str) -> tuple[UUID, str]:
    """Finish a password sign-in on a new device. Returns the user and a device token
    to remember this device. Codes for this purpose are only issued after a correct
    password, so the code alone is not enough."""
    mobile = normalise_mobile(raw_mobile)
    check_code(mobile, "second_factor", code)
    user_id = find_user_id(session, mobile)
    if user_id is None:
        raise AppError("invalid_login", "Mobile number or password is not right.", 401)
    device_token = new_token()
    set_scope(session, user_id=user_id)
    session.add(TrustedDevice(user_id=user_id, device_hash=keyed_hash(device_token), created_at=clock.now()))
    return user_id, device_token


def _is_trusted(session: Session, user_id: UUID, device_token: str) -> bool:
    with acting_as_user(session, user_id):
        return session.get(TrustedDevice, (user_id, keyed_hash(device_token))) is not None


def set_password(session: Session, user_id: UUID, password: str) -> None:
    problem = rules.password_problem(password)
    if problem:
        raise AppError("weak_password", problem, 422, "password")
    with acting_as_user(session, user_id):
        session.execute(update(User).where(User.id == user_id).values(password_hash=hash_password(password)))


def reset_password(session: Session, raw_mobile: str, code: str, new_password: str) -> UUID:
    """Owner or front desk forgot their password: prove the number, choose a new one.
    Every existing session is ended."""
    mobile = normalise_mobile(raw_mobile)
    problem = rules.password_problem(new_password)
    if problem:
        raise AppError("weak_password", problem, 422, "password")
    check_code(mobile, "password_reset", code)
    user_id = find_user_id(session, mobile)
    if user_id is None:
        raise AppError("account_not_found", "No account uses this number yet.", 404, "mobile")
    set_password(session, user_id, new_password)
    session.execute(delete(TrustedDevice).where(TrustedDevice.user_id == user_id))
    end_all_sessions(session, user_id)
    return user_id


# --- Sessions -------------------------------------------------------------------


def start_session(session: Session, user_id: UUID) -> Tokens:
    set_scope(session, user_id=user_id)
    session_id = new_id()
    secret = new_token()
    session.add(
        UserSession(
            id=session_id,
            user_id=user_id,
            refresh_hash=keyed_hash(secret),
            expires_at=refresh_expiry(),
            created_at=clock.now(),
            last_used_at=clock.now(),
        )
    )
    session.flush()
    return Tokens(
        access=issue_access_token(user_id, session_id),
        refresh=f"{user_id}.{session_id}.{secret}",
        session_id=session_id,
    )


def refresh_session(session: Session, refresh_token: str, attempt_key: str | None = None) -> Tokens | None:
    """Rotate the refresh token (B11). Using an old one again means it was stolen, so
    every session of that person ends and None is returned: the caller answers 401.

    The one exception is a repeat with the same `attempt_key`, which only the browser or
    phone that asked knows: it never got the first answer, so it gets the same one again
    (rule 4)."""
    try:
        user_text, session_text, secret = refresh_token.split(".", 2)
        user_id, session_id = UUID(user_text), UUID(session_text)
    except ValueError as exc:
        raise AppError("not_signed_in", "Please sign in again.", 401) from exc
    set_scope(session, user_id=user_id)
    row = session.get(UserSession, session_id, with_for_update=True)
    if row is None or row.revoked_at is not None or row.expires_at <= clock.now():
        raise AppError("not_signed_in", "Please sign in again.", 401)
    presented = keyed_hash(secret)
    # The same try always leads to the same next secret, which is how a repeat is recognised.
    new_secret = keyed_hash(f"refresh:{secret}:{attempt_key}") if attempt_key else new_token()
    if row.previous_refresh_hash and constant_time_equal(presented, row.previous_refresh_hash):
        if not constant_time_equal(keyed_hash(new_secret), row.refresh_hash):
            # Returning (not raising) lets the request commit the revocation.
            end_all_sessions(session, user_id)
            return None
    elif constant_time_equal(presented, row.refresh_hash):
        row.previous_refresh_hash = row.refresh_hash
        row.refresh_hash = keyed_hash(new_secret)
    else:
        raise AppError("not_signed_in", "Please sign in again.", 401)
    row.last_used_at = clock.now()
    return Tokens(
        access=issue_access_token(user_id, session_id),
        refresh=f"{user_id}.{session_id}.{new_secret}",
        session_id=session_id,
    )


def set_push_token(session: Session, session_id: UUID | None, token: str | None) -> None:
    """MSG-8: where notifications reach the phone this session is signed in on; None turns
    them off. One phone notifies one person: whoever signed in on it last. Without a
    session, the phone is forgotten: it no longer has the app."""
    session.execute(text("SELECT set_push_token(:session_id, :token)"), {"session_id": session_id, "token": token})


def phones_to_notify(session: Session, member_id: UUID) -> list[str]:
    """MSG-8: the phones where this member of the acting gym is signed in with notifications on."""
    found = session.scalars(
        text("SELECT push_tokens_for_member(:member_id, :at)"), {"member_id": member_id, "at": clock.now()}
    )
    return list(found)


def end_session(session: Session, user_id: UUID, session_id: UUID) -> None:
    session.execute(
        update(UserSession)
        .where(
            UserSession.id == session_id,
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
        .values(revoked_at=clock.now())
    )


def end_all_sessions(session: Session, user_id: UUID) -> None:
    session.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=clock.now())
    )


def end_all_sessions_for_staff(session: Session, target_user_id: UUID, gym_id: UUID) -> int:
    """AUTH-5: the owner signs a staff member out of every device. The database
    function refuses unless the person holds or held a role in this gym."""
    count = session.execute(
        text("SELECT revoke_user_sessions(:target, :gym)"),
        {"target": target_user_id, "gym": gym_id},
    ).scalar_one()
    return int(count)


# --- The person's data (USR-15, Part A "Privacy") -------------------------------------


def export_personal_data(session: Session, user_id: UUID) -> dict[str, Any]:
    """Everything kept about the signed-in person that they may take away: the account,
    consents, sign-ins, and each module's part (gyms, visits, payments, training...)."""
    user = get_user(session, user_id)
    consents = session.scalars(select(Consent).where(Consent.user_id == user_id).order_by(Consent.given_at)).all()
    sign_ins = session.scalars(
        select(UserSession).where(UserSession.user_id == user_id).order_by(UserSession.created_at)
    ).all()
    return {
        "exported_at": clock.now(),
        "account": {
            "name": user.name,
            "mobile": user.mobile,
            "date_of_birth": user.date_of_birth,
            "email": user.email,
            "google_subject": user.google_subject,
            "created_at": user.created_at,
        },
        "consents": [
            {
                "purpose": c.purpose,
                "notice_version": c.notice_version,
                "given_at": c.given_at,
                "withdrawn_at": c.withdrawn_at,
                "given_by_parent_name": c.given_by_parent_name,
                "given_by_parent_mobile": c.given_by_parent_mobile,
            }
            for c in consents
        ],
        "sign_ins": [
            {
                "signed_in_at": s.created_at,
                "last_used_at": s.last_used_at,
                "ended_at": s.revoked_at,
                "gets_phone_notifications": s.push_token is not None,
            }
            for s in sign_ins
        ],
        **privacy.collect(session, user_id),
    }


def send_deletion_code(session: Session, user_id: UUID, client_ip: str) -> None:
    """Deleting an account cannot be undone, so it needs a fresh code to the person's number."""
    request_code(session, get_user(session, user_id).mobile, "delete_account", client_ip)


def delete_account(session: Session, user_id: UUID, code: str) -> None:
    """Part A "Privacy": erase the account at the person's request.

    Refuses (409 has_gym_roles) while they hold a gym role other than member, so a gym
    is never left without its owner. Then every module erases its part: training data,
    join requests, and the person's details in gym records, whose payments stay as tax
    law requires. Last, the number is freed for a new account and every session ends.
    Raises wrong_code or code_expired for a bad code.
    """
    user = get_user(session, user_id)
    # Here too, so that a refusal does not use up the code.
    privacy.check_deletion_allowed(session, user_id)
    check_code(user.mobile, "delete_account", code)
    erase_account(session, user_id)


def erase_account(session: Session, user_id: UUID) -> None:
    """The erasing itself, once the person, or their parent, has proved they may ask for it."""
    set_scope(session, user_id=user_id)
    privacy.check_deletion_allowed(session, user_id)
    privacy.erase_everywhere(session, user_id)
    set_scope(session, user_id=user_id)
    session.execute(
        update(Consent)
        .where(Consent.user_id == user_id, Consent.withdrawn_at.is_(None))
        .values(withdrawn_at=clock.now())
    )
    session.execute(
        update(User)
        .where(User.id == user_id)
        .values(
            # The unique number is replaced, so the person can sign up again as new.
            mobile=f"deleted:{user_id}",
            name="Deleted account",
            email=None,
            date_of_birth=None,
            password_hash=None,
            google_subject=None,
            photo_key=None,
            promo_opt_out=True,
            deleted_at=clock.now(),
            version=User.version + 1,
        )
    )
    end_all_sessions(session, user_id)


def delete_old_records() -> None:
    """Delete the codes, request limits, finished jobs and ended sign-ins that are older than
    SECURITY_RECORD_DAYS. Nothing a person can see or use is among them. A code or a parent's
    link that could not be sent loses its details as soon as it could no longer be used."""
    now = clock.now()
    before = now - timedelta(days=get_settings().SECURITY_RECORD_DAYS)
    with scoped_session(scope="worker") as session:
        session.execute(
            text("UPDATE outbox SET payload = '{}' WHERE kind = 'identity.send_message' AND failed_at < :expired"),
            {"expired": now - timedelta(hours=rules.PARENT_LINK_HOURS)},
        )
        for statement in (
            "DELETE FROM otp_codes WHERE expires_at < :before",
            "DELETE FROM rate_limit_hits WHERE created_at < :before",
            "DELETE FROM outbox WHERE coalesce(done_at, failed_at) < :before",
            "DELETE FROM sessions WHERE expires_at < :before",
        ):
            session.execute(text(statement), {"before": before})


from app.modules.identity.parents import agree_as_parent as agree_as_parent  # noqa: E402
from app.modules.identity.parents import ask_parent as ask_parent  # noqa: E402
from app.modules.identity.parents import has_parents_consent as has_parents_consent  # noqa: E402
from app.modules.identity.parents import open_parent_link as open_parent_link  # noqa: E402
from app.modules.identity.parents import parents_number as parents_number  # noqa: E402
from app.modules.identity.parents import take_back_as_parent as take_back_as_parent  # noqa: E402
