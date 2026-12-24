"""Trainer rules (TRN-9, TRN-10 to TRN-12, USR-14). Pure functions."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

SHARES = ("training", "measurements", "health")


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
