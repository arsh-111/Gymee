"""Part A "How the training schedule is suggested" and "Training stats": the pure rules,
with values worked out by hand."""

from datetime import date

from app.modules.training import stats_rules
from app.modules.training.rules import (
    Answers,
    LibraryItem,
    Steps,
    TemplateInfo,
    choose_template,
    fill_days,
    is_easier_week,
    is_suitable,
    next_step,
    prescription,
)
from app.modules.training.stats_rules import Log

STEPS = Steps(weight_g=2500, reps=2, seconds=5)


def answers(**changes: object) -> Answers:
    base: dict[str, object] = {
        "goal": "general_fitness",
        "experience": "new",
        "days_per_week": 3,
        "equipment": "full_gym",
        "conditions": (),
    }
    return Answers(**{**base, **changes})  # type: ignore[arg-type]


def item(slug: str, pattern: str = "squat", **changes: object) -> LibraryItem:
    base: dict[str, object] = {
        "slug": slug,
        "body_part": "legs",
        "pattern": pattern,
        "level": "beginner",
        "equipment": ("bodyweight",),
        "unit": "reps",
        "stresses": (),
    }
    return LibraryItem(**{**base, **changes})  # type: ignore[arg-type]


TEMPLATES = [
    TemplateInfo("full-body-1", 1, ("new", "under_a_year", "over_a_year")),
    TemplateInfo("full-body-3", 3, ("new", "under_a_year")),
    TemplateInfo("push-pull-legs-3", 3, ("over_a_year",)),
    TemplateInfo("upper-lower-4", 4, ("new", "under_a_year", "over_a_year")),
    TemplateInfo("push-pull-legs-6", 6, ("over_a_year",)),
]


def test_template_is_the_most_days_asked_for_that_suits_the_experience() -> None:
    assert choose_template(TEMPLATES, answers(days_per_week=3)).slug == "full-body-3"  # type: ignore[union-attr]
    assert choose_template(TEMPLATES, answers(days_per_week=5)).slug == "upper-lower-4"  # type: ignore[union-attr]
    chosen = choose_template(TEMPLATES, answers(days_per_week=3, experience="over_a_year"))
    assert chosen is not None and chosen.slug == "push-pull-legs-3"


def test_seven_days_get_a_six_day_template_so_one_day_rests() -> None:
    chosen = choose_template(TEMPLATES, answers(days_per_week=7, experience="over_a_year"))
    assert chosen is not None and chosen.slug == "push-pull-legs-6"


def test_no_template_when_none_suits() -> None:
    assert choose_template(TEMPLATES[1:2], answers(experience="over_a_year")) is None


def test_suitable_exercises_match_level_equipment_and_injuries() -> None:
    squat = item("squat", stresses=("knee",))
    assert is_suitable(squat, answers())
    assert not is_suitable(squat, answers(conditions=("knee",)))
    assert not is_suitable(item("row", equipment=("dumbbell",)), answers(equipment="none"))
    assert is_suitable(item("row", equipment=("dumbbell",)), answers(equipment="dumbbells"))
    assert not is_suitable(item("press", level="intermediate"), answers())
    assert is_suitable(item("press", level="intermediate"), answers(experience="under_a_year"))


def test_prescriptions_follow_goal_and_experience() -> None:
    squat = item("squat")
    assert prescription(answers(), squat) == {"sets": 2, "reps": 10, "seconds": None, "rest_s": 60}
    assert prescription(answers(goal="strength", experience="over_a_year"), squat) == {
        "sets": 4,
        "reps": 6,
        "seconds": None,
        "rest_s": 150,
    }
    # New people never go below 10 repetitions; single-joint moves get two more.
    assert prescription(answers(goal="strength"), item("curl", "biceps"))["reps"] == 12
    plank = item("plank", "core_stability", unit="seconds")
    assert prescription(answers(experience="under_a_year"), plank) == {
        "sets": 3,
        "reps": None,
        "seconds": 30,
        "rest_s": 45,
    }


def test_filling_spreads_exercises_over_the_week_and_skips_impossible_slots() -> None:
    items = [item("a-squat"), item("b-squat"), item("pull", "vertical_pull", equipment=("pullup_bar",))]
    days = [{"name": "Day 1", "slots": ["squat", "vertical_pull"]}, {"name": "Day 2", "slots": ["squat"]}]
    filled = fill_days(days, items, answers(equipment="none"))
    assert [[i["exercise"] for i in day["items"]] for day in filled] == [["a-squat"], ["b-squat"]]


def test_losing_weight_adds_cardio_to_every_day() -> None:
    items = [item("squat"), item("jacks", "cardio", body_part="cardio")]
    filled = fill_days([{"name": "Day 1", "slots": ["squat"]}], items, answers(goal="lose_weight"))
    assert [i["exercise"] for i in filled[0]["items"]] == ["squat", "jacks"]


def test_same_answers_always_give_the_same_schedule() -> None:
    items = [item(f"squat-{n}") for n in range(5)]
    days = [{"name": f"Day {n}", "slots": ["squat"]} for n in range(3)]
    assert fill_days(days, items, answers()) == fill_days(days, list(reversed(items)), answers())


def test_next_step_adds_weight_once_every_set_hit_its_target() -> None:
    planned = {"exercise": "squat", "sets": 3, "reps": 10, "seconds": None}
    done = [{"exercise": "squat", "reps": 10, "weight_g": 40000}] * 3
    assert next_step(planned, done, STEPS) == {"weight_g": 42500}
    assert next_step(planned, [*done[:2], {"exercise": "squat", "reps": 8, "weight_g": 40000}], STEPS) is None
    assert next_step(planned, done[:2], STEPS) is None


def test_next_step_without_weight_adds_repetitions_or_seconds() -> None:
    push_up = {"exercise": "push-up", "sets": 2, "reps": 10, "seconds": None}
    assert next_step(push_up, [{"exercise": "push-up", "reps": 12}] * 2, STEPS) == {"reps": 12}
    plank = {"exercise": "plank", "sets": 3, "reps": None, "seconds": 30}
    assert next_step(plank, [{"exercise": "plank", "seconds": 30}] * 3, STEPS) == {"seconds": 35}


def test_easier_week_after_missed_sessions_but_never_for_a_new_schedule() -> None:
    assert is_easier_week(3, 0, 7, 2)
    assert is_easier_week(3, 1, 7, 2)
    assert not is_easier_week(3, 2, 7, 2)
    # Two days old: 3 x 2 / 7 rounds down to no sessions due yet.
    assert not is_easier_week(3, 0, 2, 2)


# --- Stats ------------------------------------------------------------------------------

WEDNESDAY = date(2026, 12, 23)


def log(day: date, *sets: dict[str, object]) -> Log:
    return Log(performed_on=day, sets=list(sets) or [{"exercise": "squat", "reps": 10, "weight_g": 0}])


def test_month_plan_counts_the_days_in_the_month() -> None:
    assert stats_rules.planned_in_month(3, WEDNESDAY) == 13  # 3 x 31 / 7 = 13.3
    assert stats_rules.planned_in_month(3, date(2026, 2, 10)) == 12  # 3 x 28 / 7


def test_done_counts_this_week_and_this_month() -> None:
    logs = [log(date(2026, 12, 21)), log(date(2026, 12, 23)), log(date(2026, 12, 20)), log(date(2026, 11, 30))]
    assert stats_rules.done_counts(logs, WEDNESDAY) == (2, 3)


def test_streak_counts_whole_weeks_and_survives_an_unfinished_week() -> None:
    logs = [log(date(2026, 12, d)) for d in (14, 16, 18, 7, 9, 11, 22)]
    # This week has 1 of 3 so far; the two weeks before were complete.
    assert stats_rules.streak_weeks(logs, 3, WEDNESDAY) == 2
    logs += [log(date(2026, 12, 23)), log(date(2026, 12, 23))]
    assert stats_rules.streak_weeks(logs, 3, WEDNESDAY) == 3
    assert stats_rules.streak_weeks([], 3, WEDNESDAY) == 0


def test_exercise_progress_shows_best_and_latest_top_sets() -> None:
    logs = [
        log(date(2026, 12, 14), {"exercise": "squat", "reps": 10, "weight_g": 40000}),
        log(
            date(2026, 12, 16),
            {"exercise": "squat", "reps": 8, "weight_g": 45000},
            {"exercise": "squat", "reps": 10, "weight_g": 42500},
        ),
        log(date(2026, 12, 21), {"exercise": "squat", "reps": 10, "weight_g": 42500}),
    ]
    (squat,) = stats_rules.exercise_progress(logs)
    assert squat["sessions"] == 3
    assert squat["best"] == {"weight_g": 45000, "reps": 8, "seconds": 0}
    assert squat["latest"] == {"weight_g": 42500, "reps": 10, "seconds": 0}
    assert squat["last_on"] == date(2026, 12, 21)


def test_muscle_days_count_each_day_once_this_week_only() -> None:
    muscles = {"squat": ("quads", "glutes"), "lunge": ("quads",)}
    logs = [
        log(date(2026, 12, 21), {"exercise": "squat"}, {"exercise": "lunge"}),
        log(date(2026, 12, 23), {"exercise": "lunge"}),
        log(date(2026, 12, 18), {"exercise": "squat"}),
    ]
    assert stats_rules.muscle_days(logs, muscles, WEDNESDAY) == {"glutes": 1, "quads": 2}
