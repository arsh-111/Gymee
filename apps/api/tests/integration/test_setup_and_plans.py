"""Phase 2: setup checklist, settings and plans (GYM-5, MEM-3, MEM-4, MEM-12 to MEM-14)."""

from tests.factories import SETUP_DETAILS, add_member, client, finish_setup, make_gym, next_mobile, plan_id_for


def test_a_new_gym_gets_default_plans_and_the_3_month_plan_has_the_default_fee() -> None:
    gym = make_gym()
    plans = client(gym.owner_id).get("/api/v1/plans").json()
    assert [p["length_months"] for p in plans] == [1, 3, 6, 12]
    three = next(p for p in plans if p["length_months"] == 3)
    assert three["price_paise"] == 250_000
    assert three["sentence"] == "Members will pay ₹2,500 for 3 months."


def test_members_cannot_be_added_until_profile_billing_and_a_plan_are_done() -> None:
    gym = make_gym()
    owner = client(gym.owner_id)
    checklist = owner.get("/api/v1/gym/setup-checklist").json()
    assert checklist["steps"] == {"profile": False, "billing": False, "plan": True, "location": False}
    assert checklist["can_add_members"] is False
    body = {"name": "Rahul", "mobile": next_mobile(), "plan_id": plan_id_for(gym, 3), "starts_on": "2026-12-23"}
    refused = client(gym.front_desk_id).post("/api/v1/members", json=body)
    assert refused.status_code == 409
    assert refused.json()["code"] == "setup_incomplete"

    finish_setup(gym)
    assert owner.get("/api/v1/gym/setup-checklist").json()["can_add_members"] is True
    assert client(gym.front_desk_id).post("/api/v1/members", json=body).status_code == 201


def test_two_owners_saving_settings_at_once_the_second_is_told_and_sees_the_newer_values() -> None:
    gym = make_gym()
    owner = client(gym.owner_id)
    version = owner.get("/api/v1/gym/settings").json()["version"]
    assert owner.put("/api/v1/gym/settings", json={"version": version, **SETUP_DETAILS}).status_code == 200
    stale = owner.put("/api/v1/gym/settings", json={"version": version, "address": "Other road"})
    assert stale.status_code == 409
    assert stale.json()["details"]["address"] == SETUP_DETAILS["address"]


def test_front_desk_can_read_but_not_change_settings_or_plans() -> None:
    gym = make_gym()
    desk = client(gym.front_desk_id)
    assert desk.get("/api/v1/gym/settings").status_code == 200
    assert desk.put("/api/v1/gym/settings", json={"version": 1, "address": "x"}).status_code == 403
    assert (
        desk.put(f"/api/v1/plans/{plan_id_for(gym, 3)}", json={"length_months": 3, "price_paise": 1}).status_code == 403
    )


def test_a_plan_without_a_fee_cannot_be_chosen_and_is_hidden_from_front_desk() -> None:
    gym = make_gym()
    finish_setup(gym)
    owner_plans = client(gym.owner_id).get("/api/v1/plans").json()
    unpriced = next(p for p in owner_plans if p["length_months"] == 1)
    assert unpriced["price_paise"] is None and unpriced["can_be_chosen"] is False
    desk_plans = client(gym.front_desk_id).get("/api/v1/plans").json()
    assert [p["length_months"] for p in desk_plans] == [3]
    body = {"name": "Rahul", "mobile": next_mobile(), "plan_id": unpriced["id"], "starts_on": "2026-12-23"}
    refused = client(gym.front_desk_id).post("/api/v1/members", json=body)
    assert refused.status_code == 409
    assert refused.json()["code"] == "plan_fee_missing"


def test_a_price_change_applies_to_new_periods_only_and_is_listed_in_history() -> None:
    gym = make_gym()
    finish_setup(gym)
    before = add_member(gym, name="Before Change")
    plan_id = plan_id_for(gym, 3)
    owner = client(gym.owner_id)
    changed = owner.put(f"/api/v1/plans/{plan_id}", json={"length_months": 3, "price_paise": 300_000})
    assert changed.status_code == 200, changed.text
    # MEM-12: the front desk sees the new fee on its next read.
    desk_plan = next(p for p in client(gym.front_desk_id).get("/api/v1/plans").json() if p["id"] == plan_id)
    assert desk_plan["price_paise"] == 300_000
    after = add_member(gym, name="After Change")
    assert before["current_period"]["price_paise"] == 250_000  # type: ignore[index]
    again = client(gym.front_desk_id).get(f"/api/v1/members/{before['id']}").json()
    assert again["current_period"]["price_paise"] == 250_000
    assert after["current_period"]["price_paise"] == 300_000  # type: ignore[index]
    history = owner.get(f"/api/v1/plans/{plan_id}/history").json()
    latest = history[0]
    assert (latest["old_price_paise"], latest["new_price_paise"]) == (250_000, 300_000)
    assert latest["changed_by_name"] and latest["changed_at"]


def test_the_owner_can_stop_offering_a_plan() -> None:
    gym = make_gym()
    plan_id = plan_id_for(gym, 3)
    response = client(gym.owner_id).post(f"/api/v1/plans/{plan_id}/offer", json={"is_offered": False})
    assert response.status_code == 200
    assert client(gym.front_desk_id).get("/api/v1/plans").json() == []
