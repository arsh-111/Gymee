"""B9 membership rules, written before the code that uses them."""

from datetime import date

import pytest

from app.modules.members.rules import (
    Period,
    StatusFacts,
    add_months,
    freeze_end,
    membership_status,
    period_end,
    renewal_start,
)


def facts(**overrides: object) -> StatusFacts:
    base: dict[str, object] = {
        "period": Period(date(2026, 1, 1), date(2026, 3, 31), is_activated=True),
        "freezes": (),
        "is_removed": False,
        "left_on": None,
        "last_visit_on": None,
    }
    base.update(overrides)
    return StatusFacts(**base)  # type: ignore[arg-type]


def status(today: date, **overrides: object) -> str:
    return membership_status(facts(**overrides), today, due_soon_days=7, inactive_after_days=30)


@pytest.mark.parametrize(
    ("start", "months", "expected"),
    [
        (date(2026, 8, 31), 6, date(2027, 2, 28)),
        (date(2027, 8, 31), 6, date(2028, 2, 29)),  # leap year
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2026, 12, 23), 3, date(2027, 3, 23)),
    ],
)
def test_adding_months_keeps_the_day_or_uses_the_last_day(start: date, months: int, expected: date) -> None:
    assert add_months(start, months) == expected


def test_three_months_from_23_december_ends_on_22_march() -> None:
    assert period_end(date(2026, 12, 23), 3) == date(2027, 3, 22)


def test_a_plan_ending_31_august_renewed_for_6_months_ends_on_the_last_day_of_february() -> None:
    start = renewal_start(today=date(2026, 8, 20), current_end=date(2026, 8, 31), visited_after_expiry=False)
    assert period_end(start, 6) == date(2027, 2, 28)


def test_paying_early_extends_from_the_current_end_date() -> None:
    assert renewal_start(date(2026, 3, 25), date(2026, 3, 31), visited_after_expiry=False) == date(2026, 4, 1)


def test_late_payment_after_visiting_starts_from_the_old_end_date() -> None:
    assert renewal_start(date(2026, 4, 20), date(2026, 3, 31), visited_after_expiry=True) == date(2026, 4, 1)


def test_late_payment_without_visits_starts_from_the_payment_date() -> None:
    assert renewal_start(date(2026, 4, 20), date(2026, 3, 31), visited_after_expiry=False) == date(2026, 4, 20)


def test_freezing_moves_the_end_date_by_the_number_of_days() -> None:
    assert freeze_end(date(2026, 3, 31), 10) == date(2026, 4, 10)


def test_status_follows_dates_payments_freezes_and_visits() -> None:
    assert status(date(2026, 2, 1)) == "active"
    assert status(date(2026, 3, 24)) == "due_soon"  # 7 days before the end date
    assert status(date(2026, 3, 23)) == "active"
    assert status(date(2026, 3, 31)) == "due_soon"  # the end date itself is still paid for
    assert status(date(2026, 4, 1)) == "expired"  # the day after an unpaid end date
    assert status(date(2026, 4, 30)) == "inactive"  # 30 days with no visit
    assert status(date(2026, 4, 29)) == "expired"


def test_visits_after_expiry_keep_a_member_expired_not_inactive() -> None:
    assert status(date(2026, 5, 10), last_visit_on=date(2026, 5, 1)) == "expired"


def test_marked_as_left_is_inactive() -> None:
    assert status(date(2026, 4, 2), left_on=date(2026, 4, 2)) == "inactive"


def test_a_member_who_leaves_during_a_paid_period_is_inactive_from_that_day() -> None:
    # USR-8: the paid days stay in the gym's records, but the person is no longer a member.
    assert status(date(2026, 2, 10), left_on=date(2026, 2, 10)) == "inactive"
    assert status(date(2026, 2, 9), left_on=date(2026, 2, 10)) == "active"
    frozen = ((date(2026, 2, 1), date(2026, 2, 28)),)
    assert status(date(2026, 2, 10), left_on=date(2026, 2, 10), freezes=frozen) == "inactive"
    unpaid = Period(date(2026, 1, 1), date(2026, 3, 31), is_activated=False)
    assert status(date(2026, 2, 10), left_on=date(2026, 2, 10), period=unpaid) == "inactive"


def test_unpaid_first_period_is_pending_payment() -> None:
    assert status(date(2026, 2, 1), period=Period(date(2026, 1, 1), date(2026, 3, 31), is_activated=False)) == (
        "pending_payment"
    )
    assert status(date(2026, 2, 1), period=None) == "pending_payment"


def test_a_freeze_shows_frozen_and_removal_wins_over_everything() -> None:
    assert status(date(2026, 2, 5), freezes=((date(2026, 2, 1), date(2026, 2, 10)),)) == "frozen"
    assert status(date(2026, 2, 5), is_removed=True) == "removed"
