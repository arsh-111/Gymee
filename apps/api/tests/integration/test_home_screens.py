"""Phase 7: home screen numbers against a hand-worked example (DSH-1, DSH-2, DSH-3, DSH-5,
APP-2, APP-3).

The gym: Iron House, closed on Sundays, ₹2,500 for 3 months. Today is Wednesday
23 December 2026, 10 am in India.

| Member | Period                    | Paid on | Visits          | Today's status        |
| Asha   | 21 Dec - 20 Mar           | 21 Dec  | 21, 22, 23 Dec  | active                |
| Bala   | 21 Dec - 20 Mar           | 21 Dec  | 21 Dec          | active                |
| Chitra | 21 Dec - 20 Mar           | 21 Dec  | none            | active                |
| Dev    | 23 Dec - 22 Mar           | 23 Dec  | none            | active                |
| Esha   | 28 Sep - 27 Dec           | 28 Sep  | none            | due soon (4 days)     |
| Farhan | imported, ended 18 Dec    | -       | none            | expired (5 days)      |
| Gita   | imported, ended 10 Nov    | -       | none            | inactive (43 days)    |

Worked out by hand:
- Active members: Asha, Bala, Chitra, Dev, Esha = 5.
- Due in 7 days (to 30 Dec): Esha = 1, at today's fee ₹2,500.
- Overdue: Farhan = 1, at today's fee ₹2,500. Gita is inactive, so not counted.
- Visits today: Asha = 1.
- Collected this month: Asha, Bala, Chitra, Dev = ₹10,000. Today: Dev = ₹2,500.
- Not visited in 10 days (current members only): Chitra, Dev, Esha = 3.
- Productivity, all paying members: Asha 3 of 3 open days = 100%; Bala 1 of 2 (today
  is not counted before a visit) = 50%; Chitra 0 of 2 = 0%; Esha 0%; Dev started today
  and has no open day yet = too early. Average of 100, 50, 0, 0 = 37.5, so 38%.
  Regular (60% or more) 1, irregular (30-59%) 1, rarely 2, too early 1.
- 3-month plans only: everyone here is on 3 months, so 38% again; 6-month plans: none.
- Busy times: Monday 8 am 2 (Asha, Bala), Tuesday 9 am 1, Wednesday 10 am 1.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import update

from app.core.clock import clock
from app.core.db import scoped_session
from app.modules.members import service as members
from app.modules.members.models import Member
from tests.factories import GymWorld, add_member, add_role, client, finish_setup, make_gym, make_user, pay

IST = ZoneInfo("Asia/Kolkata")
FEE = 250_000


def at(day: date, hour: int) -> None:
    clock.freeze(datetime(day.year, day.month, day.day, hour, tzinfo=IST).astimezone(UTC))


def check_in(gym: GymWorld, member_id: object) -> None:
    response = client(gym.front_desk_id).post(
        "/api/v1/visits/manual", json={"member_id": str(member_id)}, headers={"Idempotency-Key": str(uuid.uuid4())}
    )
    assert response.status_code == 200, response.text


def paid(gym: GymWorld, name: str, starts_on: date) -> str:
    member = add_member(gym, name=name, starts_on=starts_on.isoformat())
    pay(gym, member["id"], FEE)
    return str(member["id"])


def import_ended(gym: GymWorld, name: str, mobile: str, ended_on: date) -> None:
    start = (ended_on - timedelta(days=90)).strftime("%d/%m/%Y")
    csv = f"name,mobile,plan_months,starts_on,ends_on\n{name},{mobile},3,{start},{ended_on.strftime('%d/%m/%Y')}\n"
    response = client(gym.owner_id).post("/api/v1/members/import", files={"file": ("l.csv", csv.encode())})
    assert response.status_code == 200, response.text


def worked_example() -> tuple[GymWorld, dict[str, str]]:
    at(date(2026, 9, 28), 9)
    gym = make_gym()
    finish_setup(gym)
    ids = {"Esha": paid(gym, "Esha", date(2026, 9, 28))}
    at(date(2026, 12, 21), 8)
    import_ended(gym, "Farhan", "9811100001", date(2026, 12, 18))
    import_ended(gym, "Gita", "9811100002", date(2026, 11, 10))
    for name in ("Asha", "Bala", "Chitra"):
        ids[name] = paid(gym, name, date(2026, 12, 21))
    check_in(gym, ids["Asha"])
    check_in(gym, ids["Bala"])
    at(date(2026, 12, 22), 9)
    check_in(gym, ids["Asha"])
    at(date(2026, 12, 23), 10)
    ids["Dev"] = paid(gym, "Dev", date(2026, 12, 23))
    check_in(gym, ids["Asha"])
    return gym, ids


def test_the_owner_dashboard_matches_the_hand_worked_example() -> None:
    gym, _ = worked_example()
    body = client(gym.owner_id).get("/api/v1/dashboard").json()
    assert body["active_members"] == 5
    assert (body["due_members"], body["due_amount_paise"], body["due_soon_days"]) == (1, FEE, 7)
    assert (body["overdue_members"], body["overdue_paise"]) == (1, FEE)
    assert body["visits_today"] == 1
    assert body["collected_this_month_paise"] == 4 * FEE
    assert body["collected_today_paise"] == FEE
    assert body["not_visited_count"] == 3
    assert [m["name"] for m in body["not_visited"]] == ["Chitra", "Dev", "Esha"]
    assert body["productivity"] == {
        "members": 5,
        "average_percent": 38,
        "regular": 1,
        "irregular": 1,
        "rarely": 2,
        "too_early": 1,
    }
    assert body["plan_lengths"] == [1, 3, 6, 12]


def test_the_productivity_average_can_be_shown_for_one_plan_length() -> None:
    gym, _ = worked_example()
    owner = client(gym.owner_id)
    assert owner.get("/api/v1/dashboard", params={"plan_months": 3}).json()["productivity"]["average_percent"] == 38
    empty = owner.get("/api/v1/dashboard", params={"plan_months": 6}).json()["productivity"]
    assert empty == {"members": 0, "average_percent": None, "regular": 0, "irregular": 0, "rarely": 0, "too_early": 0}


def test_the_front_desk_sees_todays_collection_but_no_other_money_or_reports() -> None:
    gym, _ = worked_example()
    body = client(gym.front_desk_id).get("/api/v1/dashboard").json()
    assert body["collected_today_paise"] == FEE and body["active_members"] == 5
    for owner_only in ("collected_this_month_paise", "due_amount_paise", "overdue_paise", "productivity"):
        assert body[owner_only] is None, owner_only
    assert client(gym.front_desk_id).get("/api/v1/dashboard/busy-times").status_code == 403


def test_busy_times_count_visits_by_weekday_and_hour_in_the_gyms_time_zone() -> None:
    gym, _ = worked_example()
    body = client(gym.owner_id).get("/api/v1/dashboard/busy-times").json()
    counts: list[list[int]] = body["counts"]
    assert body["weeks"] == 8
    assert (counts[0][8], counts[1][9], counts[2][10]) == (2, 1, 1)
    assert sum(map(sum, counts)) == 4


def test_a_voided_payment_leaves_the_collection_totals() -> None:
    gym, ids = worked_example()
    owner = client(gym.owner_id)
    payment = owner.get(f"/api/v1/members/{ids['Dev']}/payments").json()[0]
    assert owner.post(f"/api/v1/payments/{payment['id']}/void", json={"reason": "Wrong member"}).status_code == 200
    body = owner.get("/api/v1/dashboard").json()
    assert (body["collected_this_month_paise"], body["collected_today_paise"]) == (3 * FEE, 0)


# --- The member's own screens (APP-2, APP-3) -----------------------------------------


def as_member(gym: GymWorld, member_id: str) -> Any:
    user_id = make_user("Asha")
    with scoped_session(gym_id=gym.gym_id) as session:
        members.link_account(session, gym_id=gym.gym_id, member_id=UUID(member_id), user_id=user_id)
        session.execute(update(Member).where(Member.id == UUID(member_id)).values(date_of_birth=date(1995, 4, 12)))
    add_role(gym.gym_id, user_id, "member")
    return client(user_id, gym.gym_id)


def test_the_member_sees_their_plan_days_left_and_payments_with_receipts() -> None:
    gym, ids = worked_example()
    body = as_member(gym, ids["Asha"]).get("/api/v1/me/fees").json()
    assert body["status"] == "active"
    period = body["current_period"]
    assert (period["starts_on"], period["ends_on"], period["days_left"]) == ("2026-12-21", "2027-03-20", 88)
    assert body["next_payment"] is None
    [payment] = body["payments"]
    assert payment["amount_paise"] == FEE and payment["status"] == "confirmed" and payment["invoice_id"]
    assert "recorded_by_name" not in payment and "flag_reason" not in payment


def test_a_member_due_soon_sees_what_they_will_pay_next() -> None:
    gym, ids = worked_example()
    body = as_member(gym, ids["Esha"]).get("/api/v1/me/fees").json()
    assert body["status"] == "due_soon"
    assert body["current_period"]["days_left"] == 5
    assert body["next_payment"]["kind"] == "renewal" and body["next_payment"]["amount_paise"] == FEE


def test_the_member_sees_visits_this_month_streak_and_visits_per_week() -> None:
    gym, ids = worked_example()
    body = as_member(gym, ids["Asha"]).get("/api/v1/me/visits").json()
    # Three visits this week: the current week counts once it reaches three (B9).
    assert (body["visits_this_month"], body["streak_weeks"]) == (3, 1)
    # Joined on Monday 21 December: no full week yet.
    assert body["weekly_average"] is None
    assert body["productivity"]["percent"] == 100
