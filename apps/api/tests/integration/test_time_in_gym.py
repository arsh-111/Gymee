"""Time spent in the gym and the owner's analytics (owner's request of 24 December 2026:
proposed ATT-21, ATT-22, DSH-6 to DSH-9, with DSH-4's renewal rate)."""

from datetime import date, timedelta
from typing import Any

from app.core.clock import clock
from tests.factories import client, plan_id_for
from tests.integration.test_attendance import as_member, check_in_by_desk, located_gym, member_account, open_app
from tests.integration.test_entrance import WEDNESDAY, add_device, at, card_for, paid_member, ready_gym, scan, upload
from tests.integration.test_home_screens import FEE, worked_example


def own_month(gym: Any, user_id: Any) -> dict[str, Any]:
    response = as_member(gym, user_id).get("/api/v1/me/visits")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def visits_seen_by_desk(gym: Any, member_id: Any) -> list[dict[str, Any]]:
    visits: list[dict[str, Any]] = client(gym.front_desk_id).get(f"/api/v1/members/{member_id}/visits").json()["visits"]
    return visits


def test_scanning_again_on_the_way_out_records_how_long_the_member_stayed() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    card = card_for(gym, member_id)
    device, _ = add_device(gym)
    arrived = clock.now()
    double = arrived + timedelta(minutes=2)
    left = at(WEDNESDAY, 11, 25)
    # Uploaded together, out of order, as an offline phone would.
    upload(device, [scan(card, left), scan(card, arrived), scan(card, double)])
    [visit] = visits_seen_by_desk(gym, member_id)
    assert visit["ended_at"] is not None and visit["end_method"] == "scan"
    assert visit["minutes"] == 85


def test_a_double_scan_at_the_door_is_not_a_two_minute_visit() -> None:
    gym = ready_gym()
    member_id = paid_member(gym)
    card = card_for(gym, member_id)
    device, _ = add_device(gym)
    now = clock.now()
    upload(device, [scan(card, now), scan(card, now + timedelta(minutes=2))])
    [visit] = visits_seen_by_desk(gym, member_id)
    assert (visit["ended_at"], visit["minutes"]) == (None, None)


def test_the_member_checks_out_and_sees_time_in_the_gym_this_month() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    visit = open_app(gym, user_id)["visit"]
    at_time = clock.now() + timedelta(minutes=70)
    clock.freeze(at_time)
    response = as_member(gym, user_id).post(f"/api/v1/visits/{visit['id']}/check-out")
    assert response.status_code == 200, response.text
    assert (response.json()["minutes"], response.json()["end_method"]) == (70, "member")
    month = own_month(gym, user_id)
    assert month["time"] == {"total_minutes": 70, "timed_visits": 1, "untimed_visits": 0, "average_minutes": 70}
    assert [v["minutes"] for v in month["visits"]] == [70]
    assert month["today"]["ended_at"] is not None


def test_a_member_cannot_check_out_of_someone_elses_visit_or_one_that_is_too_old() -> None:
    gym = located_gym()
    _, user_id = member_account(gym)
    _, other_user = member_account(gym)
    visit = open_app(gym, user_id)["visit"]
    other = as_member(gym, other_user).post(f"/api/v1/visits/{visit['id']}/check-out")
    assert other.status_code == 404
    clock.freeze(clock.now() + timedelta(hours=4, minutes=1))
    old = as_member(gym, user_id).post(f"/api/v1/visits/{visit['id']}/check-out")
    assert old.status_code == 409 and old.json()["code"] == "visit_not_open"


def test_the_front_desk_checks_a_member_out_and_the_record_shows_who() -> None:
    gym = located_gym()
    member_id, _ = member_account(gym)
    assert check_in_by_desk(gym, member_id).status_code == 200
    clock.freeze(clock.now() + timedelta(minutes=45))
    response = client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/check-out")
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["minutes"], body["end_method"]) == (45, "staff")
    clock.freeze(clock.now() + timedelta(hours=4))
    none_open = client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/check-out")
    assert none_open.status_code == 409 and none_open.json()["code"] == "visit_not_open"


def test_moving_a_visit_after_its_end_clears_the_end() -> None:
    gym = located_gym()
    member_id, _ = member_account(gym)
    visit = check_in_by_desk(gym, member_id).json()["visit"]
    clock.freeze(clock.now() + timedelta(minutes=30))
    client(gym.front_desk_id).post(f"/api/v1/members/{member_id}/check-out")
    # Half an hour later the owner moves the start past that check-out.
    clock.freeze(clock.now() + timedelta(minutes=30))
    later = (clock.now() - timedelta(minutes=15)).isoformat()
    body = {"action": "move", "reason": "Entered the wrong time", "started_at": later}
    response = client(gym.owner_id).post(f"/api/v1/visits/{visit['id']}/correct", json=body)
    assert response.status_code == 200, response.text
    assert (response.json()["ended_at"], response.json()["minutes"]) == (None, None)


def test_the_owner_analytics_match_the_hand_worked_example() -> None:
    """The phase 7 gym (see test_home_screens), then the desk checks Asha out at 11:30
    after her 10:00 visit. December, worked out by hand:
    - Statuses now: active 4 (Asha, Bala, Chitra, Dev), due soon 1 (Esha), expired 1
      (Farhan), inactive 1 (Gita). Paying members 5, all on the 3-month plan.
    - New members: Asha, Bala, Chitra, Dev = 4. Imports are not new members.
    - Renewal: Farhan's plan ended 18 Dec and he has not paid; 15 days have not passed,
      so ended 1, renewed 0, waiting 1, 0%. Esha's ends after today.
    - Retention: paid up on 1 Dec Esha and Farhan; on 23 Dec Esha only, 1 of 2 = 50%.
    - Paid this month: 4 members, Rs 10,000, all cash, Rs 2,500 each on average.
    - Due Esha Rs 2,500; overdue Farhan Rs 2,500; nobody part-paid.
    - Visits: Asha 21, 22, 23 Dec and Bala 21 Dec = 4 by 2 people, 2.0 each; one timed
      visit of 90 minutes.
    - Six months: Jul 0 paid up; Aug 1 (Gita from 12 Aug); Sep 3 and Rs 2,500 (Esha new);
      Oct 3; Nov 2 (Gita ended 10 Nov); Dec 5 and Rs 10,000 with 4 new.
    """
    gym, ids = worked_example()
    at(date(2026, 12, 23), 11, 30)
    assert client(gym.front_desk_id).post(f"/api/v1/members/{ids['Asha']}/check-out").status_code == 200
    response = client(gym.owner_id).get("/api/v1/analytics")
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["month"], body["through"]) == ("2026-12-01", "2026-12-23")
    assert body["statuses"] == [
        {"status": "active", "members": 4},
        {"status": "due_soon", "members": 1},
        {"status": "expired", "members": 1},
        {"status": "inactive", "members": 1},
    ]
    assert body["paying_members"] == 5
    assert body["plans"] == [{"plan_id": plan_id_for(gym, 3), "name": body["plans"][0]["name"], "members": 5}]
    assert body["new_members"] == 4
    assert body["renewal"] == {"ended": 1, "renewed": 0, "waiting": 1, "percent": 0}
    assert body["retention"] == {"at_start": 2, "kept": 1, "percent": 50}
    assert body["paid"] == {"members": 4, "amount_paise": 4 * FEE}
    assert body["average_paid_paise"] == FEE
    assert body["methods"] == [{"method": "cash", "amount_paise": 4 * FEE, "payments": 4}]
    assert (body["due"], body["overdue"]) == ({"members": 1, "amount_paise": FEE}, {"members": 1, "amount_paise": FEE})
    assert body["part_paid"] == {"members": 0, "amount_paise": 0}
    assert body["visits"] == {
        "visits": 4,
        "visiting_members": 2,
        "average_visits": 2.0,
        "timed_visits": 1,
        "total_minutes": 90,
        "average_minutes": 90,
    }
    assert [(p["name"], p["total_minutes"]) for p in body["top_by_time"]] == [("Asha", 90)]
    assert [(p["name"], p["visits"]) for p in body["top_by_visits"]] == [("Asha", 3), ("Bala", 1)]
    trend = [(m["month"][:7], m["active_members"], m["collected_paise"], m["new_members"]) for m in body["months"]]
    assert trend == [
        ("2026-07", 0, 0, 0),
        ("2026-08", 1, 0, 0),
        ("2026-09", 3, FEE, 1),
        ("2026-10", 3, 0, 0),
        ("2026-11", 2, 0, 0),
        ("2026-12", 5, 4 * FEE, 4),
    ]


def test_an_earlier_month_has_its_own_renewals_and_retention() -> None:
    gym, _ = worked_example()
    body = client(gym.owner_id).get("/api/v1/analytics", params={"month": "2026-11-15"}).json()
    assert body["through"] == "2026-11-30"
    # Gita's plan ended 10 Nov and the 15 days passed without a payment.
    assert body["renewal"] == {"ended": 1, "renewed": 0, "waiting": 0, "percent": 0}
    # Paid up on 1 Nov: Gita, Farhan, Esha; on 30 Nov: Farhan and Esha.
    assert body["retention"] == {"at_start": 3, "kept": 2, "percent": 67}
    future = client(gym.owner_id).get("/api/v1/analytics", params={"month": "2027-01-01"})
    assert future.status_code == 422 and future.json()["code"] == "future_month"


def test_only_the_owner_sees_the_analytics() -> None:
    gym, _ = worked_example()
    assert client(gym.front_desk_id).get("/api/v1/analytics").status_code == 403
