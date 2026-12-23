"""Money rules (B9). Pure functions on whole paise; no floats anywhere (rule 3)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Allocation:
    balance_paise: int
    overpaid_paise: int


def allocate(*, price_paise: int, paid_before_paise: int, amount_paise: int) -> Allocation:
    """PAY-3: what is still owed on a period after this payment, and any excess."""
    owed = max(price_paise - paid_before_paise, 0)
    return Allocation(balance_paise=max(owed - amount_paise, 0), overpaid_paise=max(amount_paise - owed, 0))


def gst_split(total_paise: int, *, rate_percent: int) -> tuple[int, int, int]:
    """PAY-5: the fee includes GST. Split it into taxable value, CGST and SGST so the
    three lines always add up to exactly what the member paid."""
    taxable = (total_paise * 100 + (100 + rate_percent) // 2) // (100 + rate_percent)
    tax = total_paise - taxable
    cgst = tax // 2
    return taxable, cgst, tax - cgst


def receipt_number(prefix: str, number: int) -> str:
    return f"{prefix}-{number:04d}"
