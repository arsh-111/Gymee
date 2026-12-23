"""B9 money rules, written before the code that uses them. All amounts are paise."""

import pytest

from app.modules.billing.rules import allocate, gst_split, receipt_number


def test_full_payment_leaves_no_balance() -> None:
    result = allocate(price_paise=250_000, paid_before_paise=0, amount_paise=250_000)
    assert (result.balance_paise, result.overpaid_paise) == (0, 0)


def test_part_payment_keeps_the_balance() -> None:
    result = allocate(price_paise=250_000, paid_before_paise=0, amount_paise=100_000)
    assert (result.balance_paise, result.overpaid_paise) == (150_000, 0)
    second = allocate(price_paise=250_000, paid_before_paise=100_000, amount_paise=150_000)
    assert (second.balance_paise, second.overpaid_paise) == (0, 0)


def test_paying_more_than_is_owed_is_reported_as_overpaid() -> None:
    result = allocate(price_paise=250_000, paid_before_paise=200_000, amount_paise=100_000)
    assert (result.balance_paise, result.overpaid_paise) == (0, 50_000)


@pytest.mark.parametrize("total", [250_000, 118_000, 1, 99_999, 1_500_050])
def test_gst_lines_always_add_up_to_the_amount_paid(total: int) -> None:
    taxable, cgst, sgst = gst_split(total, rate_percent=18)
    assert taxable + cgst + sgst == total
    assert abs(cgst - sgst) <= 1


def test_gst_on_a_fee_of_1180_rupees_is_180_rupees() -> None:
    assert gst_split(118_000, rate_percent=18) == (100_000, 9_000, 9_000)


def test_receipt_numbers_carry_the_gym_prefix_and_run_in_order() -> None:
    assert receipt_number("IH", 1) == "IH-0001"
    assert receipt_number("IH", 12345) == "IH-12345"
