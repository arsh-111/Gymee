"""Phase 9: the exercise library and its review (EXL-1 to EXL-13, rule 7), suggested and
edited schedules (USR-10, USR-11, APP-7), workout logs (USR-12), stats (USR-13) and body
measurements (APP-4)."""

import uuid
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.clock import clock
from app.core.db import scoped_session
from app.modules.training import exercises
from tests.factories import client, load_library, make_user

IST = ZoneInfo("Asia/Kolkata")
ANSWERS: dict[str, Any] = {
    "goal": "general_fitness",
    "experience": "new",
    "days_per_week": 3,
    "equipment": "full_gym",
    "conditions": ["knee"],
    "health_consent": True,
}


def at(day: date, hour: int = 10) -> None:
    clock.freeze(datetime(day.year, day.month, day.day, hour, tzinfo=IST).astimezone(UTC))


def answer(person: UUID, **changes: object) -> None:
    response = client(person).put("/api/v1/training/profile", json={**ANSWERS, **changes})
    assert response.status_code == 200, response.text


def save_log(person: UUID, performed_on: date, sets: list[dict[str, Any]], log_id: str | None = None) -> Any:
    body = {"performed_on": performed_on.isoformat(), "day_name": "Day 1", "sets": sets}
    return client(person).put(f"/api/v1/training/logs/{log_id or uuid.uuid4()}", json=body)


# --- Library and review --------------------------------------------------------------------


def test_exercises_stay_hidden_until_a_trainer_approves_them() -> None:
    reviewer = load_library(approve=False)
    person = make_user()
    assert client(person).get("/api/v1/exercises").json() == []
    assert client(person).get("/api/v1/exercises/push-up").status_code == 404

    approved = client(reviewer).post("/api/v1/review/exercises/push-up/approve")
    assert approved.status_code == 200, approved.text
    listed = client(person).get("/api/v1/exercises").json()
    assert [e["slug"] for e in listed] == ["push-up"]
    detail = client(person).get("/api/v1/exercises/push-up").json()
    assert detail["content"]["name"] == "Push-up"
    assert detail["content"]["movement"]["keys"][0]["at"] == 0


def test_a_correction_waits_for_a_trainer_while_people_keep_the_approved_version() -> None:
    reviewer = load_library()
    admin = make_user("Admin", platform_admin=True)
    person = make_user()
    content = client(person).get("/api/v1/exercises/push-up").json()["content"]

    renamed = {"content": {**content, "name": "Floor press-up"}}
    corrected = client(admin).put("/api/v1/platform/exercises/push-up", json=renamed)
    assert corrected.status_code == 200, corrected.text
    assert corrected.json() == {"slug": "push-up", "status": "approved", "is_correction": True, "version": 1}
    assert client(person).get("/api/v1/exercises/push-up").json()["content"]["name"] == "Push-up"

    waiting = client(reviewer).get("/api/v1/review/library").json()["exercises"]
    assert [(e["slug"], e["is_correction"], e["content"]["name"]) for e in waiting] == [
        ("push-up", True, "Floor press-up")
    ]
    client(reviewer).post("/api/v1/review/exercises/push-up/approve")
    detail = client(person).get("/api/v1/exercises/push-up").json()
    assert (detail["content"]["name"], detail["version"]) == ("Floor press-up", 2)
    again = client(reviewer).post("/api/v1/review/exercises/push-up/approve")
    assert again.json()["code"] == "nothing_to_approve"


def test_only_reviewers_approve_and_only_the_administrator_corrects() -> None:
    load_library(approve=False)
    admin = make_user("Admin", platform_admin=True)
    reviewer = make_user("Trainer", reviewer=True)
    assert client(admin).post("/api/v1/review/exercises/push-up/approve").status_code == 403
    content = {"name": "x"}
    assert client(reviewer).put("/api/v1/platform/exercises/new-move", json={"content": content}).status_code == 403
    assert client(make_user()).get("/api/v1/review/library").status_code == 403
    # Both see what waits.
    assert len(client(admin).get("/api/v1/review/library").json()["exercises"]) > 60
    assert len(client(reviewer).get("/api/v1/review/library").json()["templates"]) == 7


def test_a_correction_that_breaks_the_schema_is_refused() -> None:
    load_library()
    admin = make_user("Admin", platform_admin=True)
    content = client(admin).get("/api/v1/exercises/plank").json()["content"]
    content["movement"]["keys"][0]["at"] = 0.5
    response = client(admin).put("/api/v1/platform/exercises/plank", json={"content": content})
    assert response.status_code == 422


def test_loading_the_library_again_changes_nothing() -> None:
    load_library()
    with scoped_session(scope="platform") as session:
        assert exercises.load_library(session) == {"added": 0, "updated": 0, "drafted": 0}


def test_library_filters_and_similar_exercises() -> None:
    load_library()
    person = make_user()
    legs = client(person).get("/api/v1/exercises", params={"body_part": "legs", "equipment": "dumbbell"}).json()
    assert legs and all(e["body_part"] == "legs" and "dumbbell" in e["equipment"] for e in legs)
    found = client(person).get("/api/v1/exercises", params={"query": "PLANK"}).json()
    assert [e["slug"] for e in found] == ["plank", "side-plank"]
    similar = client(person).get("/api/v1/exercises/goblet-squat").json()["similar"]
    # Same movement first (a jump squat counts), then the same body part.
    assert similar and all(e["pattern"] == "squat" or e["body_part"] == "legs" for e in similar)
    assert "goblet-squat" not in [e["slug"] for e in similar]


# --- Schedules -----------------------------------------------------------------------------


def test_a_suggested_schedule_follows_the_answers_and_avoids_the_injury() -> None:
    load_library()
    person = make_user()
    answer(person)
    response = client(person).post("/api/v1/training/schedule/suggest")
    assert response.status_code == 200, response.text
    schedule = response.json()
    assert (schedule["name"], schedule["source"], schedule["version"]) == ("Full body, three days", "suggested", 1)
    assert [day["name"] for day in schedule["days"]] == ["Full body A", "Full body B", "Full body C"]
    picked = {item["exercise"] for day in schedule["days"] for item in day["items"]}
    knee_moves = {"goblet-squat", "bodyweight-squat", "leg-press", "split-squat", "reverse-lunge", "step-up"}
    assert picked and not picked & knee_moves
    first = schedule["days"][0]["items"][0]
    assert (first["sets"], first["reps"], first["rest_s"]) == (2, 10, 60)
    assert client(person).get("/api/v1/training/schedule").json() == schedule


def test_answers_that_need_a_doctor_get_no_automatic_plan() -> None:
    load_library()
    person = make_user()
    answer(person, conditions=["heart_condition"])
    response = client(person).post("/api/v1/training/schedule/suggest")
    assert (response.status_code, response.json()["code"]) == (409, "see_doctor_first")
    template = client(person).post("/api/v1/training/schedule/from-template", json={"slug": "full-body-2"})
    assert template.json()["code"] == "see_doctor_first"


def test_suggesting_needs_the_five_answers_but_a_ready_made_plan_does_not() -> None:
    load_library()
    person = make_user()
    assert client(person).post("/api/v1/training/schedule/suggest").json()["code"] == "answer_questions_first"
    templates = client(person).get("/api/v1/training/templates").json()
    assert len(templates) == 7
    response = client(person).post("/api/v1/training/schedule/from-template", json={"slug": "full-body-2"})
    assert response.status_code == 200, response.text
    assert (response.json()["source"], len(response.json()["days"])) == ("template", 2)
    missing = client(person).post("/api/v1/training/schedule/from-template", json={"slug": "no-such-plan"})
    assert missing.status_code == 404


def test_editing_a_schedule_checks_the_version_and_the_library() -> None:
    load_library()
    person = make_user()
    days = [{"name": "Monday", "items": [{"exercise": "push-up", "sets": 3, "reps": 12, "rest_s": 60}]}]
    first = client(person).put("/api/v1/training/schedule", json={"name": "Mine", "days": days, "version": 0})
    assert first.status_code == 200, first.text
    assert (first.json()["source"], first.json()["version"]) == ("own", 1)
    stale = client(person).put("/api/v1/training/schedule", json={"name": "Mine", "days": days, "version": 0})
    assert (stale.status_code, stale.json()["code"]) == (409, "stale")
    unknown = [{"name": "Monday", "items": [{"exercise": "moon-walk", "sets": 3, "reps": 12}]}]
    refused = client(person).put("/api/v1/training/schedule", json={"name": "Mine", "days": unknown, "version": 1})
    assert refused.status_code == 422
    both = [{"name": "Monday", "items": [{"exercise": "plank", "sets": 3, "reps": 10, "seconds": 30}]}]
    mixed = client(person).put("/api/v1/training/schedule", json={"name": "M", "days": both, "version": 1})
    assert mixed.status_code == 422


def test_schedules_are_private_to_each_person() -> None:
    load_library()
    person, other = make_user(), make_user("Someone Else")
    client(person).post("/api/v1/training/schedule/from-template", json={"slug": "full-body-1"})
    assert client(other).get("/api/v1/training/schedule").json() is None


# --- Workout logs ------------------------------------------------------------------------


def test_sending_the_same_workout_twice_stores_it_once() -> None:
    load_library()
    person = make_user()
    log_id = str(uuid.uuid4())
    sets = [{"exercise": "push-up", "reps": 12}, {"exercise": "push-up", "reps": 10}]
    first = save_log(person, clock.today_in("Asia/Kolkata"), sets, log_id)
    assert first.status_code == 200, first.text
    second = save_log(person, clock.today_in("Asia/Kolkata"), sets, log_id)
    assert second.json() == first.json()
    assert len(client(person).get("/api/v1/training/logs").json()) == 1


def test_a_workout_id_used_by_someone_else_is_refused_without_touching_theirs() -> None:
    load_library()
    person, other = make_user(), make_user("Someone Else")
    log_id = str(uuid.uuid4())
    save_log(person, clock.today_in("Asia/Kolkata"), [{"exercise": "plank", "seconds": 30}], log_id)
    taken = save_log(other, clock.today_in("Asia/Kolkata"), [{"exercise": "push-up", "reps": 1}], log_id)
    assert (taken.status_code, taken.json()["code"]) == (409, "log_id_taken")
    assert client(person).get("/api/v1/training/logs").json()[0]["sets"][0]["exercise"] == "plank"
    assert client(other).get("/api/v1/training/logs").json() == []


def test_workouts_in_the_future_or_with_unknown_exercises_are_refused() -> None:
    load_library()
    person = make_user()
    at(date(2026, 12, 23))
    assert save_log(person, date(2026, 12, 26), [{"exercise": "push-up", "reps": 5}]).status_code == 422
    assert save_log(person, date(2026, 12, 23), [{"exercise": "moon-walk", "reps": 5}]).status_code == 422
    # A phone a few hours ahead may already be on tomorrow.
    assert save_log(person, date(2026, 12, 24), [{"exercise": "push-up", "reps": 5}]).status_code == 200


def test_the_schedule_suggests_more_weight_after_every_set_hit_its_target() -> None:
    load_library()
    person = make_user()
    days = [{"name": "Day 1", "items": [{"exercise": "goblet-squat", "sets": 2, "reps": 10, "rest_s": 60}]}]
    client(person).put("/api/v1/training/schedule", json={"name": "Mine", "days": days, "version": 0})
    sets = [{"exercise": "goblet-squat", "reps": 10, "weight_g": 12000}] * 2
    save_log(person, clock.today_in("Asia/Kolkata"), sets)
    item = client(person).get("/api/v1/training/schedule").json()["days"][0]["items"][0]
    assert item["next"] == {"weight_g": 14500, "reps": None, "seconds": None}


def test_stats_worked_by_hand() -> None:
    load_library()
    person = make_user()
    at(date(2026, 12, 1))
    client(person).post("/api/v1/training/schedule/from-template", json={"slug": "full-body-3"})
    at(date(2026, 12, 23))
    squat = {"exercise": "goblet-squat", "reps": 10, "weight_g": 12000}
    # Weeks of 7 and 14 December complete (3 each); this week 1 so far; 30 November is last month.
    workouts = [(date(2026, 11, 30), squat), (date(2026, 12, 7), squat), (date(2026, 12, 9), squat)]
    workouts += [(date(2026, 12, 11), squat), (date(2026, 12, 14), squat), (date(2026, 12, 16), squat)]
    workouts += [(date(2026, 12, 18), {**squat, "weight_g": 14500})]
    workouts += [(date(2026, 12, 21), {**squat, "reps": 8, "weight_g": 14500})]
    for day, top_set in workouts:
        assert save_log(person, day, [top_set]).status_code == 200
    client(person).put("/api/v1/training/measurements/2026-12-01", json={"weight_g": 72000})
    client(person).put("/api/v1/training/measurements/2026-12-22", json={"weight_g": 71200, "waist_mm": 820})

    stats = client(person).get("/api/v1/training/stats").json()
    assert stats["week"] == {"done": 1, "planned": 3}
    assert stats["month"] == {"done": 7, "planned": 13}
    assert stats["streak_weeks"] == 2
    (progress,) = stats["exercises"]
    assert (progress["name"], progress["sessions"]) == ("Goblet squat", 8)
    assert progress["best"] == {"weight_g": 14500, "reps": 10, "seconds": 0}
    assert progress["latest"] == {"weight_g": 14500, "reps": 8, "seconds": 0}
    assert stats["muscle_days"]["quads"] == 1
    assert stats["weight"] == [
        {"measured_on": "2026-12-01", "weight_g": 72000},
        {"measured_on": "2026-12-22", "weight_g": 71200},
    ]


# --- Measurements and privacy ------------------------------------------------------------


def test_measurements_replace_the_same_day_and_refuse_empty_or_future_entries() -> None:
    person = make_user()
    at(date(2026, 12, 23))
    client(person).put("/api/v1/training/measurements/2026-12-23", json={"weight_g": 70000})
    client(person).put("/api/v1/training/measurements/2026-12-23", json={"weight_g": 69500, "arm_mm": 330})
    saved = client(person).get("/api/v1/training/measurements").json()
    assert [(m["measured_on"], m["weight_g"], m["arm_mm"]) for m in saved] == [("2026-12-23", 69500, 330)]
    assert client(person).put("/api/v1/training/measurements/2026-12-24", json={"weight_g": 1}).status_code == 422
    assert client(person).put("/api/v1/training/measurements/2026-12-24", json={"weight_g": 70000}).status_code == 422
    assert client(person).put("/api/v1/training/measurements/2026-12-20", json={}).status_code == 422
    assert client(make_user("Someone Else")).get("/api/v1/training/measurements").json() == []


def test_the_data_download_and_account_deletion_cover_training() -> None:
    load_library()
    person = make_user()
    client(person).post("/api/v1/training/schedule/from-template", json={"slug": "full-body-1"})
    save_log(person, clock.today_in("Asia/Kolkata"), [{"exercise": "plank", "seconds": 30}])
    client(person).put(f"/api/v1/training/measurements/{clock.today_in('Asia/Kolkata')}", json={"weight_g": 70000})
    data = client(person).get("/api/v1/me/data").json()
    assert data["schedule"]["name"] == "Full body, once a week"
    assert len(data["workouts"]) == 1 and len(data["body_measurements"]) == 1

    deleted = client(person).post("/api/v1/me/training-data/delete")
    assert deleted.status_code == 204
    assert client(person).get("/api/v1/training/schedule").json() is None
    assert client(person).get("/api/v1/training/logs").json() == []
    assert client(person).get("/api/v1/training/measurements").json() == []
