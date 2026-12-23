"""Passwords, one-time codes, tokens and hashing (NFR-6, B11)."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.clock import clock
from app.core.settings import get_settings

ACCESS_TOKEN_MINUTES = 15
REFRESH_TOKEN_DAYS = 30
_hasher = PasswordHasher()  # Argon2id with the library's current recommended cost.


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    if not password_hash:
        # Spend similar time when there is no account, so timing does not reveal it.
        _hasher.hash(password)
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def keyed_hash(value: str) -> str:
    """HMAC-SHA256 with the session secret: for codes, tokens and mobile lookups."""
    key = get_settings().SESSION_SECRET.encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def new_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def new_token() -> str:
    return secrets.token_urlsafe(32)


def constant_time_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def issue_access_token(user_id: UUID, session_id: UUID) -> str:
    now = clock.now()
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ACCESS_TOKEN_MINUTES)).timestamp()),
    }
    return jwt.encode(claims, get_settings().SESSION_SECRET, algorithm="HS256")


def read_access_token(token: str) -> tuple[UUID, UUID] | None:
    """(user_id, session_id), or None when the token is invalid or expired."""
    try:
        claims = jwt.decode(
            token,
            get_settings().SESSION_SECRET,
            algorithms=["HS256"],
            options={"verify_exp": False, "verify_iat": False},
        )
        # Expiry is checked against the shared clock so tests can move time; the library
        # would use the real clock, also for the issue time.
        if int(claims["exp"]) < int(clock.now().timestamp()):
            return None
        return UUID(claims["sub"]), UUID(claims["sid"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def refresh_expiry() -> datetime:
    return clock.now() + timedelta(days=REFRESH_TOKEN_DAYS)
