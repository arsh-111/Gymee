"""Pure rules for accounts. No database."""

from datetime import date

ADULT_AGE = 18
CODE_LIFETIME_SECONDS = 300  # AUTH-4: one-time codes expire in 5 minutes.
MAX_CODE_ATTEMPTS = 5  # AUTH-4: and lock after 5 wrong attempts.
MIN_PASSWORD_LENGTH = 8
PARENT_LINK_HOURS = 72  # As long as an invitation (AUTH-3).
NOTICE_VERSION = "2026-12-draft-5"  # Bump when the privacy notice text changes.

CONSENT_PURPOSES = ("privacy_notice", "health_data", "promotional_messages", "location")


def age_on(birth: date, today: date) -> int:
    years = today.year - birth.year
    if (today.month, today.day) < (birth.month, birth.day):
        years -= 1
    return years


def is_minor(birth: date | None, today: date) -> bool:
    """Unknown age is treated as adult only for features that do not depend on it;
    callers that need an adult (location check-in) must also require a birth date."""
    return birth is not None and age_on(birth, today) < ADULT_AGE


def password_problem(password: str) -> str | None:
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Use at least {MIN_PASSWORD_LENGTH} characters."
    if password.isdigit():
        return "Use letters as well as numbers."
    return None


GOOGLE_FLOW_SECONDS = 600  # AUTH-7: a Google sign-in, including confirming the number, must finish in 10 minutes.


def safe_next_path(path: str | None) -> str | None:
    """Where to go after signing in, only if it is a path on this site. `//host` and
    `/\\host` are other sites to a browser, so they are refused like full addresses."""
    if not path or not path.startswith("/") or path.startswith(("//", "/\\")) or any(c in path for c in "\r\n"):
        return None
    return path
