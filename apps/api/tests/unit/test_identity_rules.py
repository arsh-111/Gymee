from datetime import date

import pytest

from app.modules.identity.rules import age_on, is_minor, password_problem


def test_age_goes_up_on_the_birthday_not_before() -> None:
    assert age_on(date(2008, 12, 25), date(2026, 12, 24)) == 17
    assert age_on(date(2008, 12, 24), date(2026, 12, 24)) == 18


def test_a_person_without_a_birth_date_is_not_treated_as_a_minor() -> None:
    assert is_minor(date(2009, 1, 1), date(2026, 12, 24)) is True
    assert is_minor(None, date(2026, 12, 24)) is False


@pytest.mark.parametrize(
    ("password", "problem"),
    [("short1", "Use at least"), ("1234567890", "Use letters as well as numbers."), ("desk-pass-1", None)],
)
def test_passwords_need_length_and_more_than_digits(password: str, problem: str | None) -> None:
    found = password_problem(password)
    assert (found is None) if problem is None else (found is not None and found.startswith(problem))
