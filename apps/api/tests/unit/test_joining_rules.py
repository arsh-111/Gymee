"""USR-3 to USR-6: join codes and requests, and the five questions (USR-10). Pure rules."""

from datetime import UTC, datetime, timedelta

from app.modules.gyms import rules
from app.modules.training import rules as training_rules


def test_a_join_code_is_read_without_spaces_dashes_or_case() -> None:
    assert rules.normalise_join_code(" k7m-2qx ") == "K7M2QX"
    assert rules.normalise_join_code("K7M2Q") is None  # too short
    assert rules.normalise_join_code("K7M2QXA") is None  # too long
    assert rules.normalise_join_code("K7M2Q0") is None  # 0 is never used: it looks like O


def test_a_new_join_code_is_six_characters_without_look_alikes() -> None:
    for _ in range(50):
        code = rules.new_join_code()
        assert len(code) == 6 and rules.normalise_join_code(code) == code


def test_an_open_request_past_its_expiry_shows_as_expired() -> None:
    now = datetime(2026, 12, 24, 10, tzinfo=UTC)
    assert rules.request_state("open", now + timedelta(seconds=1), now) == "open"
    assert rules.request_state("open", now, now) == "expired"
    assert rules.request_state("declined", now - timedelta(days=9), now) == "declined"


def test_heart_condition_surgery_pregnancy_or_chest_pain_means_see_a_doctor_first() -> None:
    for condition in ("heart_condition", "recent_surgery", "pregnancy", "chest_pain"):
        assert training_rules.needs_doctor([condition, "knee"]) is True
    assert training_rules.needs_doctor(["knee", "lower_back"]) is False
    assert training_rules.needs_doctor(["none"]) is False
    assert training_rules.needs_doctor(["prefer_not_to_say"]) is False


def test_none_and_prefer_not_to_say_are_answered_alone() -> None:
    assert training_rules.conditions_problem(["none", "knee"]) is not None
    assert training_rules.conditions_problem(["prefer_not_to_say", "knee"]) is not None
    assert training_rules.conditions_problem([]) is not None
    assert training_rules.conditions_problem(["knee", "knee"]) is not None
    assert training_rules.conditions_problem(["knee", "shoulder"]) is None
    assert training_rules.conditions_problem(["none"]) is None


def test_every_health_answer_but_prefer_not_to_say_needs_health_consent() -> None:
    assert training_rules.needs_health_consent(["prefer_not_to_say"]) is False
    assert training_rules.needs_health_consent(["none"]) is True
    assert training_rules.needs_health_consent(["knee"]) is True
