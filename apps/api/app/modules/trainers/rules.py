"""Trainer rules (TRN-2, TRN-8, TRN-9, TRN-10 to TRN-12, USR-14). Pure functions."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import quote

SHARES = ("training", "measurements", "health", "diet")


@dataclass(frozen=True)
class ProfileFacts:
    photo_key: str | None
    experience_years: int | None
    languages: list[str]
    available_hours: str | None
    emergency_name: str | None
    emergency_mobile: str | None


def missing_profile_fields(facts: ProfileFacts) -> list[str]:
    """TRN-9, Part A "Trainer": what the trainer must still fill in before taking
    trainees. The introduction, gender and certificates are optional."""
    missing = []
    if not facts.photo_key:
        missing.append("photo")
    if facts.experience_years is None:
        missing.append("experience_years")
    if not facts.languages:
        missing.append("languages")
    if not (facts.available_hours or "").strip():
        missing.append("available_hours")
    if not (facts.emergency_name or "").strip() or not facts.emergency_mobile:
        missing.append("emergency_contact")
    return missing


def clean_shares(shares: Iterable[str]) -> list[str]:
    """USR-14: the choices in a fixed order, unknown ones dropped, each once."""
    chosen = set(shares)
    return [share for share in SHARES if share in chosen]


def next_weekday(today: date, weekday: int) -> date:
    """TRN-10: an exercise for "Monday" is due on the coming Monday, today included."""
    return today + timedelta(days=(weekday - today.weekday()) % 7)


def item_state(due_on: date, is_done: bool, today: date) -> str:
    """TRN-12: done, missed (its day passed without a tick) or to do."""
    if is_done:
        return "done"
    return "missed" if due_on < today else "to_do"


def progress(states: Iterable[str]) -> dict[str, int]:
    """How many items are done, missed and still to do."""
    counts = {"done": 0, "missed": 0, "to_do": 0}
    for state in states:
        counts[state] += 1
    return counts


ARRANGEMENTS = ("none", "fixed", "share", "both")
_UPI_ID = re.compile(r"^[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9.-]{1,64}$")


def fee_status(next_due_on: date | None, today: date, due_soon_days: int) -> str:
    """TRN-8: a training fee's own status, apart from the gym membership."""
    if next_due_on is None:
        return "no_fee"
    if next_due_on < today:
        return "overdue"
    return "due_soon" if next_due_on <= today + timedelta(days=due_soon_days) else "paid_up"


def gym_pays_trainer(
    arrangement: str, fixed_monthly_paise: int | None, share_percent: int | None, collected: int
) -> int:
    """TRN-2, Part A "Gym fee and trainer fee": the fixed monthly amount and the agreed
    share of the training fees collected, in whole paise rounded down."""
    fixed = fixed_monthly_paise or 0 if arrangement in ("fixed", "both") else 0
    share = collected * (share_percent or 0) // 100 if arrangement in ("share", "both") else 0
    return fixed + share


def fee_receiver(arrangement: str) -> str:
    """Part A: training fees go to the trainer unless the gym collects them for a share."""
    return "gym" if arrangement in ("share", "both") else "trainer"


def is_upi_id(text: str) -> bool:
    return bool(_UPI_ID.match(text))


def upi_link(upi_id: str, payee: str, amount_paise: int, note: str) -> str:
    """TRN-5: the standard UPI deep link a payment QR code carries; any UPI app opens it."""
    rupees = f"{amount_paise // 100}.{amount_paise % 100:02d}"
    return f"upi://pay?pa={quote(upi_id)}&pn={quote(payee)}&am={rupees}&cu=INR&tn={quote(note)}"
