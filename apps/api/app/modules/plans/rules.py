"""Pure plan rules."""

from app.core.money import format_rupees

# Part A "What the owner can change": 1, 3, 6 and 12 months listed; only 3 months has a
# fee to start with (₹2,500). These are first values, which the owner then changes.
DEFAULT_PLANS: tuple[tuple[int, int | None], ...] = ((1, None), (3, 250_000), (6, None), (12, None))


def plan_name(length_months: int) -> str:
    return "1 month" if length_months == 1 else f"{length_months} months"


def fee_sentence(length_months: int, price_paise: int | None) -> str:
    """The one sentence the owner checks before saving (Part A, fee change step 2)."""
    if price_paise is None:
        return f"Nobody can choose the {plan_name(length_months)} plan until it has a fee."
    return f"Members will pay {format_rupees(price_paise)} for {plan_name(length_months)}."
