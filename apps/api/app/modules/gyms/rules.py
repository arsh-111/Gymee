"""Pure rules for gyms. No database."""

import re
import secrets

INVITATION_HOURS = 72  # GYM-4
GYM_CODE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# Six characters without look-alikes (0/O, 1/I/L), so codes read aloud at the desk work.
JOIN_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def is_valid_gym_code(code: str) -> bool:
    return 3 <= len(code) <= 40 and bool(GYM_CODE.match(code))


def new_join_code() -> str:
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(6))


def invitation_link(base_url: str, token: str) -> str:
    return f"{base_url.rstrip('/')}/invite/{token}"
