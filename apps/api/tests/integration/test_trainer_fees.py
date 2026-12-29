"""Release 2: training fees (TRN-2, TRN-4 to TRN-6, TRN-8, DSH-4) and diet plans (APP-6)."""

import uuid
from datetime import date, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import scoped_session
from app.core.settings import get_settings
from app.modules.reminders import service as reminders
from tests.factories import client, deliver_messages, make_user
from tests.integration.test_entrance import WEDNESDAY
from tests.integration.test_trainers import sent, trainee, trainer_gym

THREE_THOUSAND = 300_000


@pytest.fixture(autouse=True)
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "FEATURE_TRAINER_FEES", True)
    monkeypatch.setattr(get_settings(), "FEATURE_DIET_PLANS", True)


def set_fee(trainer: TestClient, engagement_id: str, starts_on: date = WEDNESDAY) -> dict[str, Any]:
    body = {"fee_paise": THREE_THOUSAND, "fee_months": 1, "starts_on": starts_on.isoformat()}
    response = trainer.put(f"/api/v1/engagements/{engagement_id}/fee", json=body)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def record(trainer: TestClient, engagement_id: str, key: str | None = None, **extra: Any) -> Response:
    body = {"method": "cash", "paid_on": WEDNESDAY.isoformat(), "idempotency_key": key or str(uuid.uuid4()), **extra}
    response = trainer.post(f"/api/v1/engagements/{engagement_id}/payments", json=body)
    assert response.status_code == 201, response.text
    return response


def view(trainer: TestClient, engagement_id: str) -> dict[str, Any]:
    response = trainer.get(f"/api/v1/engagements/{engagement_id}")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def own_fees(gym: Any, user_id: UUID) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = client(user_id, gym.gym_id).get("/api/v1/me/training-fees").json()
    return result


# --- Training fees ------------------------------------------------------------------------


def test_a_trainer_sets_a_fee_takes_cash_and_the_member_is_paid_up_with_a_receipt() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    assert view(trainer, engagement_id)["fees"]["status"] == "no_fee"
    assert set_fee(trainer, engagement_id)["status"] == "due_soon"  # due today

    key = str(uuid.uuid4())
    first = record(trainer, engagement_id, key, reference=" ").json()
    assert first["amount_paise"] == THREE_THOUSAND and first["receipt_number"] == "TR-0001"
    assert (first["period_starts_on"], first["period_ends_on"]) == ("2026-12-23", "2027-01-22")
    # Rule 4: the same payment sent twice is recorded once.
    assert record(trainer, engagement_id, key).json()["id"] == first["id"]
    assert len(sent("trainer_fee_receipt")) == 1

    fee = own_fees(gym, user_id)[0]
    assert (fee["status"], fee["next_due_on"], len(fee["payments"])) == ("paid_up", "2027-01-23", 1)
    rows = trainer.get("/api/v1/engagements").json()
    assert rows[0]["fee_status"] == "paid_up"

    # Two months at once: the server works out the amount and the period.
    second = record(trainer, engagement_id, periods=2, method="upi", reference="UPI-778").json()
    assert second["amount_paise"] == 2 * THREE_THOUSAND and second["receipt_number"] == "TR-0002"
    assert (second["period_starts_on"], second["period_ends_on"]) == ("2027-01-23", "2027-03-22")


def test_gym_fees_and_training_fees_never_mix() -> None:
    gym = trainer_gym()
    trainer, engagement_id, member_id, user_id = trainee(gym)
    gym_payments = client(gym.owner_id).get(f"/api/v1/members/{member_id}/payments").json()
    gym_fees = client(user_id, gym.gym_id).get("/api/v1/me/fees").json()
    set_fee(trainer, engagement_id)
    record(trainer, engagement_id)
    assert client(gym.owner_id).get(f"/api/v1/members/{member_id}/payments").json() == gym_payments
    assert client(user_id, gym.gym_id).get("/api/v1/me/fees").json()["status"] == gym_fees["status"]


def test_a_voided_training_fee_makes_its_period_due_again_and_payments_are_never_edited() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    set_fee(trainer, engagement_id)
    payment = record(trainer, engagement_id).json()
    voided = trainer.post(f"/api/v1/trainer-payments/{payment['id']}/void", json={"reason": "Typed twice"})
    assert voided.status_code == 200 and voided.json()["is_voided"]
    again = trainer.post(f"/api/v1/trainer-payments/{payment['id']}/void", json={"reason": "Typed twice"})
    assert again.status_code == 409
    fee = own_fees(gym, user_id)[0]
    assert (fee["status"], fee["next_due_on"]) == ("due_soon", "2026-12-23")
    assert fee["payments"][0]["void_reason"] == "Typed twice"
    # Rule 3, even past the app: the database refuses edits and deletes.
    with pytest.raises(DBAPIError), scoped_session(gym_id=gym.gym_id) as session:
        session.execute(text("UPDATE trainer_payments SET amount_paise = 1"))


def test_another_trainer_cannot_void_or_record_for_someone_elses_trainee() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, _ = trainee(gym)
    set_fee(trainer, engagement_id)
    payment = record(trainer, engagement_id).json()
    other, _, _, _ = trainee(gym)
    assert other.post(f"/api/v1/trainer-payments/{payment['id']}/void", json={"reason": "Not mine"}).status_code == 404
    body = {"method": "cash", "paid_on": WEDNESDAY.isoformat(), "idempotency_key": str(uuid.uuid4())}
    assert other.post(f"/api/v1/engagements/{engagement_id}/payments", json=body).status_code == 404


def test_a_payment_needs_a_fee_and_a_date_that_is_not_in_the_future() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, _ = trainee(gym)
    body = {"method": "cash", "paid_on": WEDNESDAY.isoformat(), "idempotency_key": str(uuid.uuid4())}
    no_fee = trainer.post(f"/api/v1/engagements/{engagement_id}/payments", json=body)
    assert no_fee.status_code == 409 and no_fee.json()["code"] == "no_fee"
    set_fee(trainer, engagement_id)
    future = {**body, "paid_on": (WEDNESDAY + timedelta(days=1)).isoformat()}
    assert trainer.post(f"/api/v1/engagements/{engagement_id}/payments", json=future).status_code == 422


def test_training_fee_reminders_go_on_their_own_due_date_once() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, _ = trainee(gym)
    set_fee(trainer, engagement_id, starts_on=WEDNESDAY + timedelta(days=3))
    owner = client(gym.owner_id)
    version = owner.get("/api/v1/gym/settings").json()["version"]
    assert owner.put("/api/v1/gym/settings", json={"version": version, "reminder_days": [3]}).status_code == 200
    reminders.send_due_reminders(gym.gym_id)
    reminders.send_due_reminders(gym.gym_id)
    found = [m for m in deliver_messages() if m["template"] == "trainer_fee_reminder"]
    assert len(found) == 1
    # Paid: no more reminders for that date.
    record(trainer, engagement_id)
    reminders.send_due_reminders(gym.gym_id)
    assert len([m for m in deliver_messages() if m["template"] == "trainer_fee_reminder"]) == 1


def test_the_upi_code_is_the_trainers_own_only_while_the_fee_goes_to_the_trainer() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    version = trainer.get("/api/v1/me/trainer-profile").json()["version"]
    bad = trainer.put("/api/v1/me/trainer-profile", json={"version": version, "upi_id": "not an id"})
    assert bad.status_code == 422 and bad.json()["code"] == "invalid_upi_id"
    saved = trainer.put("/api/v1/me/trainer-profile", json={"version": version, "upi_id": "vikram@okaxis"})
    assert saved.status_code == 200, saved.text
    set_fee(trainer, engagement_id)
    fee = own_fees(gym, user_id)[0]
    assert fee["receiver"] == "trainer" and fee["upi_link"].startswith("upi://pay?pa=vikram%40okaxis&")
    trainer_id = saved.json()["id"]
    shared = {"arrangement": "share", "share_percent": 40}
    assert client(gym.owner_id).put(f"/api/v1/trainers/{trainer_id}/arrangement", json=shared).status_code == 200
    fee = own_fees(gym, user_id)[0]
    assert (fee["receiver"], fee["upi_link"]) == ("gym", None)


def test_the_owner_sets_the_arrangement_and_sees_what_each_trainer_collected_and_is_owed() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, _ = trainee(gym)
    trainer_id = trainer.get("/api/v1/me/trainer-profile").json()["id"]
    owner = client(gym.owner_id)
    url = f"/api/v1/trainers/{trainer_id}/arrangement"
    missing = owner.put(url, json={"arrangement": "both", "share_percent": 40})
    assert missing.status_code == 422 and missing.json()["code"] == "missing_amount"
    both = {"arrangement": "both", "fixed_monthly_paise": 1_500_000, "share_percent": 40}
    saved = owner.put(url, json=both).json()
    assert (saved["pay_arrangement"], saved["fixed_monthly_paise"], saved["share_percent"]) == ("both", 1_500_000, 40)
    set_fee(trainer, engagement_id)
    record(trainer, engagement_id)
    report = owner.get("/api/v1/trainer-collections", params={"month": "2026-12-01"}).json()
    row = report["trainers"][0]
    assert (row["collected_paise"], row["payments"], row["gym_pays_paise"]) == (THREE_THOUSAND, 1, 1_620_000)
    assert report["collected_paise"] == THREE_THOUSAND
    january = owner.get("/api/v1/trainer-collections", params={"month": "2027-01-01"}).json()
    assert january["trainers"][0]["collected_paise"] == 0
    # The front desk sees no trainer money (Part A roles).
    desk = client(gym.front_desk_id, gym.gym_id).get("/api/v1/trainer-collections", params={"month": "2026-12-01"})
    assert desk.status_code == 403


def test_turning_training_fees_off_hides_them(monkeypatch: pytest.MonkeyPatch) -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    set_fee(trainer, engagement_id)
    monkeypatch.setattr(get_settings(), "FEATURE_TRAINER_FEES", False)
    body = {"fee_paise": THREE_THOUSAND, "fee_months": 1}
    refused = trainer.put(f"/api/v1/engagements/{engagement_id}/fee", json=body)
    assert refused.status_code == 409 and refused.json()["code"] == "feature_off"
    assert own_fees(gym, user_id) == []
    assert view(trainer, engagement_id)["fees"] is None
    assert trainer.get("/api/v1/engagements").json()[0]["fee_status"] is None
    report = client(gym.owner_id).get("/api/v1/trainer-collections", params={"month": "2026-12-01"})
    assert report.status_code == 409


# --- Diet plans (APP-6) -------------------------------------------------------------------

BREAKFAST = {"meal": "breakfast", "foods": "Poha with peanuts, one glass of milk"}
DINNER = {"meal": "dinner", "foods": "Two rotis, dal, salad", "note": "Before 9 pm"}
ANSWERS = {
    "food_preference": "vegetarian",
    "allergies": "Peanuts",
    "foods_avoided": "Mushrooms",
    "health_consent": True,
}


def test_a_trainer_writes_a_diet_plan_and_the_member_sees_it_with_their_own_answers() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    member = client(user_id, gym.gym_id)
    assert member.put("/api/v1/me/diet-preferences", json=ANSWERS).status_code == 200
    # Not shared yet: the trainer sees no answers.
    assert view(trainer, engagement_id)["diet"] == {"plan": None, "preferences": None}
    shares = {"shares": ["training", "diet"]}
    assert member.put(f"/api/v1/engagements/{engagement_id}/shares", json=shares).status_code == 200
    assert view(trainer, engagement_id)["diet"]["preferences"]["allergies"] == "Peanuts"

    plan = {"meals": [BREAKFAST, DINNER], "note": "Drink 3 litres of water a day."}
    saved = trainer.post(f"/api/v1/engagements/{engagement_id}/diet-plans", json=plan)
    assert saved.status_code == 201, saved.text
    newer = trainer.post(f"/api/v1/engagements/{engagement_id}/diet-plans", json={"meals": [DINNER]})
    assert newer.status_code == 201
    assert len(sent("diet_plan_added")) == 1  # told once a day at most

    own = member.get("/api/v1/me/diet").json()
    assert [m["meal"] for m in own["plan"]["meals"]] == ["dinner"]
    assert own["preferences"]["food_preference"] == "vegetarian"
    # The plan stays in the member's history after the trainer goes.
    assert member.post(f"/api/v1/engagements/{engagement_id}/end").status_code == 200
    assert member.get("/api/v1/me/diet").json()["plan"]["id"] == newer.json()["id"]


def test_diet_is_in_the_data_download_and_goes_with_the_training_data() -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    person = client(user_id)
    assert person.put("/api/v1/me/diet-preferences", json=ANSWERS).status_code == 200
    plan = trainer.post(f"/api/v1/engagements/{engagement_id}/diet-plans", json={"meals": [BREAKFAST]})
    assert plan.status_code == 201
    download = person.get("/api/v1/me/data").json()
    assert download["diet"]["preferences"]["allergies"] == "Peanuts" and len(download["diet"]["plans"]) == 1
    assert person.post("/api/v1/me/training-data/delete").status_code == 204
    assert person.get("/api/v1/me/diet").json() == {"plan": None, "preferences": None}


def test_allergies_need_the_health_consent_and_go_when_it_is_withdrawn() -> None:
    person = client(make_user())
    without = {**ANSWERS, "health_consent": False}
    refused = person.put("/api/v1/me/diet-preferences", json=without)
    assert refused.status_code == 422 and refused.json()["code"] == "health_consent_required"
    assert person.put("/api/v1/me/diet-preferences", json={**without, "allergies": " "}).status_code == 200
    assert "health_data" not in person.get("/api/v1/me").json()["consents"]
    assert person.put("/api/v1/me/diet-preferences", json=ANSWERS).status_code == 200
    assert "health_data" in person.get("/api/v1/me").json()["consents"]
    assert person.put("/api/v1/training/health-consent", json={"is_given": False}).status_code == 204
    left = person.get("/api/v1/me/diet").json()["preferences"]
    assert left == {"food_preference": "vegetarian", "allergies": "", "foods_avoided": "Mushrooms"}


def test_turning_diet_plans_off_hides_them(monkeypatch: pytest.MonkeyPatch) -> None:
    gym = trainer_gym()
    trainer, engagement_id, _, user_id = trainee(gym)
    monkeypatch.setattr(get_settings(), "FEATURE_DIET_PLANS", False)
    refused = trainer.post(f"/api/v1/engagements/{engagement_id}/diet-plans", json={"meals": [BREAKFAST]})
    assert refused.status_code == 409 and refused.json()["code"] == "feature_off"
    assert client(user_id).get("/api/v1/me/diet").status_code == 409
    assert view(trainer, engagement_id)["diet"] is None
