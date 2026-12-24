"""Trainers (TRN-1, TRN-3, TRN-7, TRN-9 to TRN-13, APP-5, USR-14, EXL-8)."""

import io
from datetime import timedelta
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from PIL import Image

from app.core.db import scoped_session
from app.modules.trainers.models import Assignment
from app.modules.training.models import BodyMeasurement, Schedule
from tests.factories import add_member, client, deliver_messages, latest_code, load_library, next_mobile
from tests.integration.test_attendance import as_member, check_in_by_desk, member_account
from tests.integration.test_entrance import WEDNESDAY, at, ready_gym

PROFILE = {
    "introduction": "Strength and mobility for beginners.",
    "experience_years": 5,
    "languages": ["Marathi", "Hindi"],
    "available_hours": "6-10 am and 5-9 pm",
    "emergency_name": "Asha Joshi",
    "emergency_mobile": "98111 22233",
}
SQUAT = {"kind": "exercise", "exercise": "goblet-squat", "sets": 3, "reps": 12, "weight_g": 8000, "weekday": 3}
PLANK = {"kind": "exercise", "exercise": "plank", "sets": 3, "seconds": 40, "weekday": 4}
PUSH_UP = {"kind": "exercise", "exercise": "push-up", "sets": 3, "reps": 10, "weekday": 4}


def photo() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (400, 400), "blue").save(buffer, format="JPEG")
    return buffer.getvalue()


def add_trainer(gym: Any, name: str = "Vikram Joshi") -> tuple[dict[str, Any], str, str]:
    """The owner adds a trainer. Returns the trainer record, their mobile and the link."""
    mobile = next_mobile()
    body = {"name": name, "mobile": mobile, "speciality": "Strength", "joined_on": "2026-12-01"}
    added = client(gym.owner_id).post("/api/v1/trainers", json=body)
    assert added.status_code == 201, added.text
    return added.json()["trainer"], mobile, added.json()["link"]


def accept_invitation(gym: Any, mobile: str, link: str) -> TestClient:
    """The trainer accepts from WhatsApp with a code; no password is needed."""
    token = link.rsplit("/", 1)[-1]
    trainer = client()
    assert trainer.post(f"/api/v1/invitations/{token}/send-code").status_code == 202
    accepted = trainer.post(f"/api/v1/invitations/{token}/accept", json={"code": latest_code(mobile)})
    assert accepted.status_code == 200, accepted.text
    trainer.headers["X-Gym-Id"] = str(gym.gym_id)
    return trainer


def complete_profile(trainer: TestClient) -> dict[str, Any]:
    uploaded = trainer.post("/api/v1/me/trainer-profile/photo", files={"photo": ("me.jpg", photo())})
    assert uploaded.status_code == 200, uploaded.text
    saved = trainer.put("/api/v1/me/trainer-profile", json={**PROFILE, "version": uploaded.json()["version"]})
    assert saved.status_code == 200, saved.text
    body: dict[str, Any] = saved.json()
    return body


def ready_trainer(gym: Any, name: str = "Vikram Joshi") -> tuple[TestClient, str]:
    """A trainer who joined and completed their details. Returns their client and id."""
    record, mobile, link = add_trainer(gym, name)
    trainer = accept_invitation(gym, mobile, link)
    complete_profile(trainer)
    return trainer, record["id"]


def trainer_gym() -> Any:
    gym = ready_gym()
    load_library()
    return gym


def ask(trainer: TestClient, member_id: UUID) -> str:
    asked = trainer.post("/api/v1/engagements", json={"member_id": str(member_id)})
    assert asked.status_code == 201, asked.text
    engagement_id: str = asked.json()["id"]
    return engagement_id


def accept(gym: Any, user_id: UUID, engagement_id: str, shares: list[str]) -> dict[str, Any]:
    response = as_member(gym, user_id).post(f"/api/v1/engagements/{engagement_id}/accept", json={"shares": shares})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def trainee(gym: Any, *, shares: list[str] | None = None) -> tuple[TestClient, str, UUID, UUID]:
    """A ready trainer with one member who accepted. Returns (trainer, engagement id,
    member id, member's user id)."""
    trainer, _ = ready_trainer(gym)
    member_id, user_id = member_account(gym, consent=False)
    engagement_id = ask(trainer, member_id)
    accept(gym, user_id, engagement_id, ["training", "measurements"] if shares is None else shares)
    return trainer, engagement_id, member_id, user_id


def sent(template: str) -> list[dict[str, Any]]:
    return [m for m in deliver_messages() if m["template"] == template]


def test_a_trainer_joins_from_the_invitation_and_completes_their_details_before_taking_trainees() -> None:
    gym = trainer_gym()
    record, mobile, link = add_trainer(gym)
    assert record["status"] == "invited" and record["pay_arrangement"] == "none"
    trainer = accept_invitation(gym, mobile, link)
    own = trainer.get("/api/v1/me/trainer-profile").json()
    assert own["status"] == "profile_incomplete"
    assert own["missing"] == ["photo", "experience_years", "languages", "available_hours", "emergency_contact"]
    member_id, _ = member_account(gym, consent=False)
    early = trainer.post("/api/v1/engagements", json={"member_id": str(member_id)})
    assert early.status_code == 409 and early.json()["code"] == "trainer_profile_incomplete"
    assert complete_profile(trainer)["status"] == "active"
    listed = client(gym.owner_id).get("/api/v1/trainers").json()
    assert [(t["name"], t["status"]) for t in listed] == [("Vikram Joshi", "active")]


def test_the_same_number_cannot_be_added_twice_and_only_the_owner_adds_trainers() -> None:
    gym = trainer_gym()
    _, mobile, _ = add_trainer(gym)
    again = client(gym.owner_id).post(
        "/api/v1/trainers", json={"name": "Again", "mobile": mobile, "speciality": "Yoga", "joined_on": "2026-12-01"}
    )
    assert again.status_code == 409 and again.json()["code"] == "trainer_exists"
    desk = client(gym.front_desk_id).post(
        "/api/v1/trainers", json={"name": "X", "mobile": next_mobile(), "speciality": "Yoga", "joined_on": "2026-12-01"}
    )
    assert desk.status_code == 403


def test_a_trainer_sees_only_names_until_the_member_accepts() -> None:
    gym = trainer_gym()
    trainer, _ = ready_trainer(gym)
    member_id, user_id = member_account(gym, consent=False)
    as_member(gym, user_id).put("/api/v1/training/measurements/2026-12-23", json={"weight_g": 72000})
    picks = trainer.get("/api/v1/trainer/members").json()
    assert {"member_id", "name", "has_account", "state"} == set(picks[0])
    engagement_id = ask(trainer, member_id)
    [notice] = sent("trainer_request")
    assert notice["params"]["trainer_name"] == "Vikram Joshi"
    view = trainer.get(f"/api/v1/engagements/{engagement_id}").json()
    assert view["member_name"] and view["attendance"] is None and view["shared"] is None
    early = trainer.post(f"/api/v1/engagements/{engagement_id}/assignments", json={"items": [SQUAT]})
    assert early.status_code == 404
    again = trainer.post("/api/v1/engagements", json={"member_id": str(member_id)})
    assert again.status_code == 409 and again.json()["code"] == "already_asked"


def test_after_a_no_the_trainer_waits_before_asking_the_same_member_again() -> None:
    gym = trainer_gym()
    trainer, _ = ready_trainer(gym)
    member_id, user_id = member_account(gym, consent=False)
    first = ask(trainer, member_id)
    as_member(gym, user_id).post(f"/api/v1/engagements/{first}/decline")
    again = trainer.post("/api/v1/engagements", json={"member_id": str(member_id)})
    assert again.status_code == 409 and again.json()["code"] == "asked_recently"
    trainer_user = UUID(trainer.get("/api/v1/me").json()["user_id"])
    at(WEDNESDAY + timedelta(days=8), 10)
    later = client(trainer_user, gym.gym_id).post("/api/v1/engagements", json={"member_id": str(member_id)})
    assert later.status_code == 201, later.text


def test_a_member_without_an_account_cannot_be_asked() -> None:
    gym = trainer_gym()
    trainer, _ = ready_trainer(gym)
    member = add_member(gym)
    response = trainer.post("/api/v1/engagements", json={"member_id": str(member["id"])})
    assert response.status_code == 409 and response.json()["code"] == "member_has_no_account"


def test_the_member_chooses_what_the_trainer_sees_and_the_database_holds_to_it() -> None:
    gym = trainer_gym()
    trainer, engagement_id, member_id, user_id = trainee(gym, shares=["training"])
    check_in_by_desk(gym, member_id)
    member = as_member(gym, user_id)
    member.post("/api/v1/training/schedule/from-template", json={"slug": "full-body-2"})
    member.put("/api/v1/training/measurements/2026-12-23", json={"weight_g": 72000})
    view = trainer.get(f"/api/v1/engagements/{engagement_id}").json()
    assert view["shared"]["schedule"]["name"] and view["shared"]["measurements"] is None
    assert view["shared"]["profile"] is None
    [visit] = view["attendance"]["visits"]
    assert set(visit) == {"visit_on", "started_at", "ended_at", "minutes"}  # not the desk's notes
    trainer_user = UUID(trainer.get("/api/v1/me").json()["user_id"])
    with scoped_session(gym_id=gym.gym_id, user_id=trainer_user) as session:
        assert session.get(Schedule, user_id) is not None
        assert session.query(BodyMeasurement).filter_by(user_id=user_id).count() == 0
    changed = member.put(f"/api/v1/engagements/{engagement_id}/shares", json={"shares": ["measurements"]})
    assert changed.status_code == 200 and changed.json()["shares"] == ["measurements"]
    view = trainer.get(f"/api/v1/engagements/{engagement_id}").json()
    assert view["shared"]["schedule"] is None and len(view["shared"]["measurements"]) == 1
    with scoped_session(gym_id=gym.gym_id, user_id=trainer_user) as session:
        assert session.get(Schedule, user_id) is None


def test_a_member_has_one_trainer_at_a_time() -> None:
    gym = trainer_gym()
    first, _ = ready_trainer(gym, "Vikram Joshi")
    second, _ = ready_trainer(gym, "Neha Shah")
    member_id, user_id = member_account(gym, consent=False)
    first_request, second_request = ask(first, member_id), ask(second, member_id)
    accept(gym, user_id, first_request, ["training"])
    assert accept(gym, user_id, first_request, ["training"])["status"] == "active"
    clash = as_member(gym, user_id).post(f"/api/v1/engagements/{second_request}/accept", json={"shares": []})
    assert clash.status_code == 409 and clash.json()["code"] == "has_trainer"
    declined = as_member(gym, user_id).post(f"/api/v1/engagements/{second_request}/decline")
    assert declined.json()["status"] == "declined"


def test_a_trainer_assigns_three_exercises_and_one_task_and_sees_what_the_trainee_ticked_off() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    task = {"kind": "task", "title": "20-minute walk", "due_on": "2026-12-24", "note": "Easy pace"}
    items = {"items": [SQUAT, PLANK, PUSH_UP, task]}
    given = trainer.post(f"/api/v1/engagements/{engagement_id}/assignments", json=items)
    assert given.status_code == 201, given.text
    assert [(i["due_on"], i["state"]) for i in given.json()] == [
        ("2026-12-24", "to_do"),
        ("2026-12-25", "to_do"),
        ("2026-12-25", "to_do"),
        ("2026-12-24", "to_do"),
    ]
    more = trainer.post(f"/api/v1/engagements/{engagement_id}/assignments", json={"items": [task]})
    assert more.status_code == 201
    [notice] = sent("assignment_added")  # one message a day per trainer, however many batches
    assert notice["params"]["count"] == "4"
    member = as_member(gym, user_id)
    items = member.get("/api/v1/me/assignments").json()["items"]
    assert [i["exercise_name"] or i["title"] for i in items][:1] == ["Goblet squat"]
    ticked = member.put(f"/api/v1/assignments/{items[0]['id']}/check", json={"is_done": True, "comment": "Felt good"})
    assert ticked.status_code == 200 and ticked.json()["state"] == "done"
    trainer_user = UUID(trainer.get("/api/v1/me").json()["user_id"])
    at(WEDNESDAY + timedelta(days=3), 10)
    trainer = client(trainer_user, gym.gym_id)  # signed in again: three days outlast the session
    progress = trainer.get(f"/api/v1/engagements/{engagement_id}").json()["assignments"]["progress"]
    assert progress == {"done": 1, "missed": 4, "to_do": 0}
    row = next(r for r in trainer.get("/api/v1/engagements").json() if r["id"] == engagement_id)
    assert row["progress"] == progress


def test_assigning_refuses_unapproved_exercises_and_past_due_dates() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, _ = trainee(gym)
    path = f"/api/v1/engagements/{engagement_id}/assignments"
    unknown = trainer.post(path, json={"items": [{**SQUAT, "exercise": "no-such-move"}]})
    assert unknown.status_code == 422 and unknown.json()["code"] == "unknown_exercise"
    late = trainer.post(path, json={"items": [{"kind": "task", "title": "Walk", "due_on": "2026-12-22"}]})
    assert late.status_code == 422 and late.json()["code"] == "due_in_past"


def test_a_done_item_stays_but_an_open_one_can_be_taken_back() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    given = trainer.post(f"/api/v1/engagements/{engagement_id}/assignments", json={"items": [SQUAT, PLANK]}).json()
    as_member(gym, user_id).put(f"/api/v1/assignments/{given[0]['id']}/check", json={"is_done": True})
    kept = trainer.delete(f"/api/v1/assignments/{given[0]['id']}")
    assert kept.status_code == 409 and kept.json()["code"] == "already_done"
    assert trainer.delete(f"/api/v1/assignments/{given[1]['id']}").status_code == 204
    assert len(as_member(gym, user_id).get("/api/v1/me/assignments").json()["items"]) == 1


def test_another_trainer_cannot_see_or_change_someone_elses_trainee() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, _ = trainee(gym)
    other, _ = ready_trainer(gym, "Neha Shah")
    given = trainer.post(f"/api/v1/engagements/{engagement_id}/assignments", json={"items": [SQUAT]}).json()
    assert other.get(f"/api/v1/engagements/{engagement_id}").status_code == 404
    assert other.delete(f"/api/v1/assignments/{given[0]['id']}").status_code == 404
    assert other.post(f"/api/v1/engagements/{engagement_id}/end").status_code == 404
    someone = client(member_account(gym, consent=False)[1])
    assert someone.put(f"/api/v1/assignments/{given[0]['id']}/check", json={"is_done": True}).status_code == 404


def test_ending_keeps_the_members_history_and_stops_the_trainer_seeing_it() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    trainer.post(f"/api/v1/engagements/{engagement_id}/assignments", json={"items": [SQUAT]})
    ended = as_member(gym, user_id).post(f"/api/v1/engagements/{engagement_id}/end")
    assert ended.json()["status"] == "ended" and ended.json()["end_reason"] == "member"
    assert as_member(gym, user_id).post(f"/api/v1/engagements/{engagement_id}/end").status_code == 200
    assert trainer.get(f"/api/v1/engagements/{engagement_id}").status_code == 404
    assert len(as_member(gym, user_id).get("/api/v1/me/assignments").json()["items"]) == 1
    trainer_user = UUID(trainer.get("/api/v1/me").json()["user_id"])
    with scoped_session(gym_id=gym.gym_id, user_id=trainer_user) as session:
        assert session.query(Assignment).filter_by(user_id=user_id).count() == 0
        assert session.get(Schedule, user_id) is None


def test_a_template_goes_to_several_trainees_at_once() -> None:
    gym = trainer_gym()
    trainer, first, _, first_user = trainee(gym)
    second_member, second_user = member_account(gym, consent=False)
    second = ask(trainer, second_member)
    accept(gym, second_user, second, ["training"])
    items = [{k: v for k, v in SQUAT.items() if k != "kind"}, {k: v for k, v in PLANK.items() if k != "kind"}]
    saved = trainer.post("/api/v1/assignment-templates", json={"name": "Week one", "items": items})
    assert saved.status_code == 201, saved.text
    path = f"/api/v1/assignment-templates/{saved.json()['id']}/assign"
    result = trainer.post(path, json={"engagement_ids": [first, second]})
    assert result.json() == {"trainees": 2, "items": 4}
    for user in (first_user, second_user):
        assert len(as_member(gym, user).get("/api/v1/me/assignments").json()["items"]) == 2
    stranger = trainer.post(path, json={"engagement_ids": [first, str(UUID(int=7))]})
    assert stranger.status_code == 404
    assert len(as_member(gym, first_user).get("/api/v1/me/assignments").json()["items"]) == 2


def test_when_a_trainer_leaves_their_trainees_are_asked_to_move_and_told() -> None:
    gym = trainer_gym()
    trainer, _, _, user_id = trainee(gym)
    old_id = trainer.get("/api/v1/me/trainer-profile").json()["id"]
    record, mobile, link = add_trainer(gym, "Neha Shah")
    accept_invitation(gym, mobile, link)
    owner = client(gym.owner_id)
    not_ready = owner.post(f"/api/v1/trainers/{old_id}/leave", json={"move_to": record["id"]})
    assert not_ready.status_code == 409 and not_ready.json()["code"] == "new_trainer_not_ready"
    successor, successor_id = ready_trainer(gym, "Rohit Kale")
    deliver_messages()
    left = owner.post(f"/api/v1/trainers/{old_id}/leave", json={"move_to": successor_id})
    assert left.json() == {"ended": 1, "moved": 1}
    # The role ended at once, so the gym is no longer theirs to act in (USR-7).
    assert trainer.get("/api/v1/me").json()["gyms"] == []
    assert trainer.get("/api/v1/engagements").status_code == 404
    moved, first = sent("trainer_request")  # newest first
    assert (moved["params"]["trainer_name"], first["params"]["trainer_name"]) == ("Rohit Kale", "Vikram Joshi")
    [request] = as_member(gym, user_id).get("/api/v1/me/engagements").json()
    assert (request["status"], request["trainer"]["name"], request["shares"]) == ("proposed", "Rohit Kale", [])
    assert "mobile" not in request["trainer"]
    assert successor.get(f"/api/v1/engagements/{request['id']}").json()["shared"] is None
    again = owner.post(f"/api/v1/trainers/{old_id}/leave", json={})
    assert again.status_code == 409 and again.json()["code"] == "trainer_left"


def test_leaving_the_gym_ends_the_trainers_access() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    assert client(user_id).post(f"/api/v1/me/gyms/{gym.gym_id}/leave").status_code == 204
    assert trainer.get(f"/api/v1/engagements/{engagement_id}").status_code == 404
    trainer_user = UUID(trainer.get("/api/v1/me").json()["user_id"])
    with scoped_session(gym_id=gym.gym_id, user_id=trainer_user) as session:
        assert session.get(Schedule, user_id) is None


def test_deleting_training_data_clears_trainer_items_too() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    trainer.post(f"/api/v1/engagements/{engagement_id}/assignments", json={"items": [SQUAT]})
    assert client(user_id).post("/api/v1/me/training-data/delete").status_code == 204
    assert client(user_id).get("/api/v1/me/assignments").json()["items"] == []


def test_a_stale_profile_edit_is_refused() -> None:
    gym = trainer_gym()
    trainer, _ = ready_trainer(gym)
    current = trainer.get("/api/v1/me/trainer-profile").json()
    stale = trainer.put("/api/v1/me/trainer-profile", json={"version": current["version"] - 1, "experience_years": 6})
    assert stale.status_code == 409 and stale.json()["code"] == "stale_version"
