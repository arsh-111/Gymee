"""AUTH-7: "Continue with Google".

A Google account has no mobile number, and the app knows people by their number (USR-1),
so the first Google sign-in ends on the usual code screen: once the person proves their
number, that account remembers the Google account and later Google sign-ins need nothing
else. Owners and front desk keep their password (AUTH-2), as with codes.

Between the steps, state lives in two short-lived signed cookies the browser cannot read:
the flow (state, nonce, PKCE verifier, where to go next) and the Google account waiting to
be linked.
"""

import base64
import hashlib
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

import jwt
from sqlalchemy import text, update
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.db import acting_as_user
from app.core.errors import AppError, not_found
from app.core.security import constant_time_equal, new_token
from app.core.settings import get_settings
from app.integrations.google import GoogleSignIn, GoogleSignInError, get_google_sign_in
from app.modules.identity import rules
from app.modules.identity.models import User
from app.modules.identity.service import get_user, has_staff_role

CALLBACK_PATH = "/api/v1/auth/google/callback"


@dataclass(frozen=True)
class GoogleStart:
    url: str
    flow_cookie: str


@dataclass(frozen=True)
class GoogleOutcome:
    """Exactly one of: a signed-in user, a Google account waiting for the number, or a problem."""

    user_id: UUID | None = None
    link_cookie: str | None = None
    problem: str | None = None
    next_path: str | None = None


def _provider() -> GoogleSignIn:
    provider = get_google_sign_in()
    if provider is None:
        raise not_found()
    return provider


def is_available() -> bool:
    return get_google_sign_in() is not None


def _redirect_uri() -> str:
    return get_settings().APP_BASE_URL.rstrip("/") + CALLBACK_PATH


def _sign(purpose: str, claims: dict[str, Any]) -> str:
    expires = clock.now() + timedelta(seconds=rules.GOOGLE_FLOW_SECONDS)
    payload = {**claims, "purpose": purpose, "exp": int(expires.timestamp())}
    return jwt.encode(payload, get_settings().SESSION_SECRET, algorithm="HS256")


def _read(purpose: str, token: str | None) -> dict[str, Any] | None:
    """The claims of an unexpired cookie made by _sign for this purpose, or None. The purpose
    keeps a flow cookie from being used as a link cookie, and either from being a session."""
    if not token:
        return None
    try:
        claims: dict[str, Any] = jwt.decode(
            token, get_settings().SESSION_SECRET, algorithms=["HS256"], options={"verify_exp": False}
        )
    except jwt.PyJWTError:
        return None
    # Checked against the shared clock so tests can move time (as for access tokens).
    if claims.get("purpose") != purpose or int(claims.get("exp", 0)) < int(clock.now().timestamp()):
        return None
    return claims


def start(next_path: str | None) -> GoogleStart:
    """Begin a Google sign-in: the address to send the browser to, and the flow cookie.
    Raises 404 when Google sign-in is off."""
    provider = _provider()
    state, nonce, verifier = new_token(), new_token(), new_token()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    flow = _sign(
        "google_flow",
        {"state": state, "nonce": nonce, "verifier": verifier, "next": rules.safe_next_path(next_path)},
    )
    url = provider.authorization_url(state=state, nonce=nonce, code_challenge=challenge, redirect_uri=_redirect_uri())
    return GoogleStart(url=url, flow_cookie=flow)


def user_for_subject(session: Session, subject: str) -> UUID | None:
    value = session.execute(text("SELECT user_id_for_google_subject(:s)"), {"s": subject}).scalar_one()
    return UUID(str(value)) if value else None


def finish(session: Session, *, code: str | None, state: str | None, flow_cookie: str | None) -> GoogleOutcome:
    """Google sent the browser back. Never raises for what the person or Google did: each
    problem (`failed`, `password_required`) comes back for the sign-in screen to explain."""
    provider = _provider()
    flow = _read("google_flow", flow_cookie)
    # The state must match the cookie this browser got at the start, or someone else's
    # sign-in is being finished here (login CSRF).
    if flow is None or not code or not state or not constant_time_equal(state, str(flow["state"])):
        return GoogleOutcome(problem="failed")
    next_path = flow.get("next")
    try:
        found = provider.identity_for(
            code=code, code_verifier=str(flow["verifier"]), redirect_uri=_redirect_uri(), nonce=str(flow["nonce"])
        )
    except GoogleSignInError:
        return GoogleOutcome(problem="failed", next_path=next_path)
    user_id = user_for_subject(session, found.subject)
    if user_id is None:
        link = _sign("google_link", {"sub": found.subject, "email": found.email, "name": found.name})
        return GoogleOutcome(link_cookie=link, next_path=next_path)
    if has_staff_role(session, user_id):
        # AUTH-2: owners and front desk must use their password.
        return GoogleOutcome(problem="password_required", next_path=next_path)
    return GoogleOutcome(user_id=user_id, next_path=next_path)


def pending(link_cookie: str | None) -> dict[str, str | None] | None:
    """The Google account waiting to be linked, for the code screen to name."""
    claims = _read("google_link", link_cookie)
    return {"email": claims.get("email"), "name": claims.get("name")} if claims else None


def link_pending(session: Session, user_id: UUID, link_cookie: str | None) -> None:
    """Called once the person has proved their number (code sign-in or sign-up): remember the
    waiting Google account on their account. Does nothing without a valid link cookie.
    Raises 409 google_in_use when that Google account already signs in to someone else."""
    claims = _read("google_link", link_cookie)
    if claims is None:
        return
    subject = str(claims["sub"])
    owner = user_for_subject(session, subject)
    if owner is not None and owner != user_id:
        raise AppError("google_in_use", "This Google account already signs in to another account.", 409)
    email = claims.get("email")
    keeps_email = get_user(session, user_id).email is not None
    with acting_as_user(session, user_id):
        values: dict[str, Any] = {"google_subject": subject}
        if email and not keeps_email:
            values["email"] = email
        session.execute(update(User).where(User.id == user_id).values(**values, version=User.version + 1))


def unlink(session: Session, user_id: UUID) -> None:
    """Stop signing in with Google. The number and code always still work."""
    with acting_as_user(session, user_id):
        session.execute(update(User).where(User.id == user_id).values(google_subject=None, version=User.version + 1))
