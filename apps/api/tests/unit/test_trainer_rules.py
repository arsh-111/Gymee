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
