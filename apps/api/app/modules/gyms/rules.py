"""Pure rules for gyms. No database."""

import re
import secrets
from datetime import datetime

INVITATION_HOURS = 72  # GYM-4
GYM_CODE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# Six characters without look-alikes (0/O, 1/I/L), so codes read aloud at the desk work.
JOIN_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
JOIN_CODE_LENGTH = 6


def is_valid_gym_code(code: str) -> bool:
    return 3 <= len(code) <= 40 and bool(GYM_CODE.match(code))


def new_join_code() -> str:
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(JOIN_CODE_LENGTH))


def normalise_join_code(raw: str) -> str | None:
    """USR-3: codes are read aloud and typed on phones, so case, spaces and dashes do not
    matter. None when it cannot be a code at all."""
    code = re.sub(r"[\s-]", "", raw).upper()
    if len(code) != JOIN_CODE_LENGTH or any(ch not in JOIN_CODE_ALPHABET for ch in code):
        return None
    return code


def request_state(status: str, expires_at: datetime, now: datetime) -> str:
    """USR-4: an open request counts as expired from its expiry time, with no job needed."""
    return "expired" if status == "open" and expires_at <= now else status


def invitation_link(base_url: str, token: str) -> str:
    return f"{base_url.rstrip('/')}/invite/{token}"
