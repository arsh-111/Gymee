"""Mobile numbers are stored in one form: +91 followed by 10 digits."""

import re

from app.core.errors import AppError

_INDIAN_MOBILE = re.compile(r"^[6-9]\d{9}$")


def normalise_mobile(raw: str, field: str = "mobile") -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not _INDIAN_MOBILE.match(digits):
        raise AppError("invalid_mobile", "Enter a 10-digit mobile number.", 422, field=field)
    return f"+91{digits}"


def mask_mobile(mobile: str) -> str:
    """+91 98XXX XX210: enough to recognise, not enough to call."""
    digits = mobile[-10:]
    return f"+91 {digits[:2]}XXX XX{digits[-3:]}"
