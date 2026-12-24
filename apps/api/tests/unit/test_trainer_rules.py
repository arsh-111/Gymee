from datetime import date

from app.modules.trainers import rules

WEDNESDAY = date(2026, 12, 23)


def complete() -> rules.ProfileFacts:
    return rules.ProfileFacts("photo.jpg", 4, ["Marathi", "Hindi"], "6-10 am", "Asha", "+919800000001")


def test_a_complete_profile_misses_nothing() -> None:
    assert rules.missing_profile_fields(complete()) == []


def test_a_new_trainer_must_add_photo_experience_languages_hours_and_emergency_contact() -> None:
    empty = rules.ProfileFacts(None, None, [], "  ", "Asha", None)
    assert rules.missing_profile_fields(empty) == [
        "photo",
        "experience_years",
        "languages",
        "available_hours",
        "emergency_contact",
    ]


def test_zero_years_of_experience_counts_as_answered() -> None:
    facts = rules.ProfileFacts("photo.jpg", 0, ["Hindi"], "evenings", "Asha", "+919800000001")
    assert rules.missing_profile_fields(facts) == []


def test_shares_keep_a_fixed_order_and_drop_unknown_or_repeated_choices() -> None:
    assert rules.clean_shares(["health", "training", "health", "payments"]) == ["training", "health"]
    assert rules.clean_shares([]) == []


def test_an_exercise_for_a_weekday_is_due_on_the_coming_one_today_included() -> None:
    assert rules.next_weekday(WEDNESDAY, 2) == WEDNESDAY
    assert rules.next_weekday(WEDNESDAY, 3) == date(2026, 12, 24)
    assert rules.next_weekday(WEDNESDAY, 0) == date(2026, 12, 28)
    assert rules.next_weekday(WEDNESDAY, 1) == date(2026, 12, 29)


def test_an_item_is_done_missed_once_its_day_passed_or_still_to_do() -> None:
    assert rules.item_state(date(2026, 12, 20), True, WEDNESDAY) == "done"
    assert rules.item_state(date(2026, 12, 22), False, WEDNESDAY) == "missed"
    assert rules.item_state(WEDNESDAY, False, WEDNESDAY) == "to_do"


def test_progress_counts_each_state() -> None:
    assert rules.progress(["done", "missed", "done", "to_do"]) == {"done": 2, "missed": 1, "to_do": 1}
    assert rules.progress([]) == {"done": 0, "missed": 0, "to_do": 0}


# --- Training fees (TRN-2, TRN-8) -------------------------------------------------------


def test_a_training_fee_is_paid_up_due_soon_or_overdue_on_its_own_dates() -> None:
    assert rules.fee_status(None, WEDNESDAY, 7) == "no_fee"
    assert rules.fee_status(date(2027, 1, 31), WEDNESDAY, 7) == "paid_up"
    assert rules.fee_status(date(2026, 12, 30), WEDNESDAY, 7) == "due_soon"
    assert rules.fee_status(WEDNESDAY, WEDNESDAY, 7) == "due_soon"
    assert rules.fee_status(date(2026, 12, 22), WEDNESDAY, 7) == "overdue"


def test_what_the_gym_pays_a_trainer_follows_the_arrangement() -> None:
    assert rules.gym_pays_trainer("none", 1_500_000, 40, 1_000_000) == 0
    assert rules.gym_pays_trainer("fixed", 1_500_000, None, 1_000_000) == 1_500_000
    assert rules.gym_pays_trainer("share", None, 40, 1_000_000) == 400_000
    assert rules.gym_pays_trainer("both", 1_500_000, 40, 1_000_000) == 1_900_000
    # Whole paise, rounded down: 33% of ₹10.01 is 330.33 paise.
    assert rules.gym_pays_trainer("share", None, 33, 1_001) == 330


def test_training_fees_go_to_the_trainer_unless_the_gym_shares_them() -> None:
    assert rules.fee_receiver("none") == "trainer"
    assert rules.fee_receiver("fixed") == "trainer"
    assert rules.fee_receiver("share") == "gym"
    assert rules.fee_receiver("both") == "gym"


def test_a_upi_payment_link_carries_the_payee_amount_and_note() -> None:
    link = rules.upi_link("arjun@okaxis", "Arjun Rao", 250_000, "Training fee")
    assert link == "upi://pay?pa=arjun%40okaxis&pn=Arjun%20Rao&am=2500.00&cu=INR&tn=Training%20fee"
    assert rules.is_upi_id("arjun.rao-1@okhdfcbank")
    assert not rules.is_upi_id("arjun@")
    assert not rules.is_upi_id("not an id")
