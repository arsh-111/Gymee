"""A parent's consent for someone under 18 (Part A "Privacy"; DPDP Act s. 9, Rules r. 10).

The person gives a parent's number, and the parent gets a link on their own phone. Only an
adult can agree there. Until then nothing they typed is saved: the link carries it,
encrypted, and only a keyed hash of each number stays, for the request limits. The same link
takes the consent back later, as easily as it was given.

service.py re-exports this, so other modules still import only service.py.
"""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.core.clock import clock
from app.core.crypto import decrypt, encrypt
from app.core.db import acting_as_user
from app.core.errors import AppError
from app.core.mobile import normalise_mobile
from app.core.settings import get_settings
from app.modules.identity import rules, service
from app.modules.identity.models import Consent


@dataclass(frozen=True)
class _Asked:
    """What a parent's link carries."""

    child_name: str
    child_mobile: str
    date_of_birth: date
    parent_mobile: str
    expires_at: datetime


def _today() -> date:
    return clock.now().date()


def _link_for(asked: _Asked) -> str:
    # After the #, which browsers never send, so the link's contents stay out of every log.
    return f"{get_settings().APP_BASE_URL.rstrip('/')}/parent#{encrypt(json.dumps(vars(asked), default=str))}"


def _read(token: str) -> _Asked:
    try:
        values = json.loads(decrypt(token) or "")
        return _Asked(
            values["child_name"],
            values["child_mobile"],
            date.fromisoformat(values["date_of_birth"]),
            values["parent_mobile"],
            datetime.fromisoformat(values["expires_at"]),
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise _expired() from exc


def _expired() -> AppError:
    return AppError("parent_link_expired", "This link has expired. Ask your child to send a new one.", 410)


def parents_number(raw: str | None, child_mobile: str) -> str:
    """The parent's number, or 422 when it is missing, wrong or the child's own."""
    if not raw or not raw.strip():
        raise AppError(
            "parent_consent_required", "A parent or guardian must agree for under-18s.", 422, "parent_mobile"
        )
    mobile = normalise_mobile(raw, field="parent_mobile")
    if mobile == child_mobile:
        raise AppError("parent_number_is_own", "Enter your parent's number, not your own.", 422, "parent_mobile")
    return mobile


def ask_parent(
    session: Session, *, child_name: str, child_mobile: str, date_of_birth: date, parent_mobile: str
) -> None:
    """Send the link to the parent's phone. Raises 429 after CODE_REQUESTS_PER_NUMBER
    links to one parent, or from one child, in a day."""
    limit = get_settings().CODE_REQUESTS_PER_NUMBER
    # The child's own first: a child who has used it up must not use up the parent's too.
    rate_limit.hit("parent_link_from", child_mobile, limit, timedelta(days=1))
    rate_limit.hit("parent_link", parent_mobile, limit, timedelta(days=1))
    expires_at = clock.now() + timedelta(hours=rules.PARENT_LINK_HOURS)
    asked = _Asked(child_name.strip(), child_mobile, date_of_birth, parent_mobile, expires_at)
    params = {
        # Anyone can type a name and any number, so the name must not carry a link or a number.
        "child_name": " ".join(re.sub(r"[./:@\d]", " ", child_name).split())[:40],
        "app_name": get_settings().APP_NAME,
        "link": _link_for(asked),
    }
    service.queue_message(session, parent_mobile, "parent_consent", params)


def _parents_consent(session: Session, user_id: UUID) -> Consent | None:
    return session.scalars(
        select(Consent).where(
            Consent.user_id == user_id,
            Consent.purpose == "privacy_notice",
            Consent.withdrawn_at.is_(None),
            Consent.given_by_parent_mobile.is_not(None),
        )
    ).first()


def has_parents_consent(session: Session, user_id: UUID) -> bool:
    """Whether a parent has agreed on their own phone for the signed-in person."""
    return _parents_consent(session, user_id) is not None


def _child_agreed_for(session: Session, asked: _Asked) -> UUID | None:
    """The account this parent has agreed to, while the person is still under 18."""
    user_id = service.find_user_id(session, asked.child_mobile)
    if user_id is None:
        return None
    with acting_as_user(session, user_id):
        consent = _parents_consent(session, user_id)
    is_theirs = consent is not None and consent.given_by_parent_mobile == asked.parent_mobile
    is_minor = rules.is_minor(service.get_user(session, user_id).date_of_birth, _today())
    return user_id if is_theirs and is_minor else None


def open_parent_link(session: Session, token: str) -> tuple[str, bool]:
    """The child's name, and whether this parent has already agreed. A link that was
    agreed to keeps working, to take the consent back. Raises 410 parent_link_expired."""
    asked = _read(token)
    has_agreed = _child_agreed_for(session, asked) is not None
    if not has_agreed and asked.expires_at <= clock.now():
        raise _expired()
    return asked.child_name, has_agreed


def agree_as_parent(session: Session, token: str, *, name: str, date_of_birth: date) -> None:
    """The parent agrees: their name and number are kept as the proof, and the child gets
    the account, or may finish their gym profile, and a message. Agreeing twice changes
    nothing. Raises 410 parent_link_expired and 422 parent_not_adult: the birth date of an
    account on the parent's number outweighs the one typed here (Rules r. 10)."""
    asked = _read(token)
    # Two answers at once would make two accounts or two consents: the second one waits.
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:mobile))"), {"mobile": asked.child_mobile})
    if _child_agreed_for(session, asked):
        return
    if asked.expires_at <= clock.now():
        raise _expired()
    if not name.strip():
        raise AppError("invalid_input", "Enter your name.", 422, "name")
    parent_id = service.find_user_id(session, asked.parent_mobile)
    held = service.get_user(session, parent_id).date_of_birth if parent_id else None
    if rules.is_minor(held or date_of_birth, _today()):
        raise AppError("parent_not_adult", "Only a parent or guardian aged 18 or over can agree.", 422)

    user_id = service.find_user_id(session, asked.child_mobile)
    if user_id is None:
        user_id = service.create_user(session, mobile=asked.child_mobile, name=asked.child_name)
    with acting_as_user(session, user_id):
        service.get_user(session, user_id).date_of_birth = asked.date_of_birth
        # What they agreed to as an adult, before this birth date was known, does not count.
        for purpose in ("privacy_notice", "promotional_messages", "location"):
            service.withdraw_consent(session, user_id, purpose)
        service.record_consent(session, user_id, "privacy_notice", parent=(name.strip(), asked.parent_mobile))
        session.flush()
    link = f"{get_settings().APP_BASE_URL.rstrip('/')}/login"
    params = {"name": asked.child_name, "app_name": get_settings().APP_NAME, "link": link}
    service.queue_message(session, asked.child_mobile, "parent_agreed", params)


def take_back_as_parent(session: Session, token: str) -> None:
    """The parent withdraws their consent, so the account is closed and erased as if the
    child had deleted it. Repeating it changes nothing. Raises 410 parent_link_expired for
    someone who is 18 by now: the account is theirs alone."""
    asked = _read(token)
    user_id = service.find_user_id(session, asked.child_mobile)
    if user_id is None:
        return
    if _child_agreed_for(session, asked) is None:
        raise _expired()
    service.erase_account(session, user_id)
