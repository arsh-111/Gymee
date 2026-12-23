"""Time in the gym and the owner's analytics (DSH-4, proposed ATT-21, DSH-6 to DSH-9)."""

import uuid
from datetime import UTC, date, datetime, timedelta

from app.modules.attendance import rules as attendance_rules
from app.modules.attendance.service import VisitTime
from app.modules.members.service import PaidPeriod
from app.modules.reports import rules

T0 = datetime(2026, 12, 23, 4, 30, tzinfo=UTC)
TEN = timedelta(minutes=10)
PLAN = uuid.uuid4()


def period(member: uuid.UUID, starts: date, ends: date, paid: date | None = None, source: str = "new") -> PaidPeriod:
    return PaidPeriod(member, PLAN, starts, ends, paid or starts, source)


def test_a_second_scan_within_10_minutes_is_a_double_scan_not_leaving() -> None:
    assert attendance_rules.later_end(T0, None, T0 + timedelta(minutes=9), min_gap=TEN) is None
    assert attendance_rules.later_end(T0, None, T0 + TEN, min_gap=TEN) == T0 + TEN


def test_an_earlier_sign_never_shortens_a_visit() -> None:
    end = T0 + timedelta(minutes=80)
    assert attendance_rules.later_end(T0, end, T0 + timedelta(minutes=30), min_gap=TEN) is None
    assert attendance_rules.later_end(T0, end, T0 + timedelta(minutes=95), min_gap=TEN) == T0 + timedelta(minutes=95)


def test_visit_minutes_round_down_and_unknown_without_a_check_out() -> None:
    assert attendance_rules.visit_minutes(T0, T0 + timedelta(minutes=74, seconds=59)) == 74
    assert attendance_rules.visit_minutes(T0, None) is None


def test_the_time_summary_counts_untimed_visits_apart() -> None:
    assert attendance_rules.time_summary([60, None, 75, None]) == {
        "total_minutes": 135,
        "timed_visits": 2,
        "untimed_visits": 2,
        "average_minutes": 68,
    }
    assert attendance_rules.time_summary([None])["average_minutes"] is None


def test_renewal_rate_counts_early_and_grace_payments_and_waits_inside_the_grace_days() -> None:
    early, late_ok, too_late, waiting, gone = (uuid.uuid4() for _ in range(5))
    periods = [
        # Paid the next period a week before the end: renewed.
        period(early, date(2026, 9, 10), date(2026, 12, 9)),
        period(early, date(2026, 12, 10), date(2027, 3, 9), paid=date(2026, 12, 2)),
        # Ended 5 Dec, paid 20 Dec: exactly 15 days later, renewed.
        period(late_ok, date(2026, 9, 6), date(2026, 12, 5)),
        period(late_ok, date(2026, 12, 20), date(2027, 3, 19)),
        # Ended 1 Dec, paid 17 Dec: 16 days later, lost.
        period(too_late, date(2026, 9, 2), date(2026, 12, 1)),
        period(too_late, date(2026, 12, 17), date(2027, 3, 16)),
        # Ended 18 Dec, not paid, 5 days ago: still waiting.
        period(waiting, date(2026, 9, 19), date(2026, 12, 18)),
        # Ends after today: not counted yet.
        period(gone, date(2026, 9, 28), date(2026, 12, 27)),
    ]
    rate = rules.renewal_rate(periods, date(2026, 12, 1), date(2026, 12, 31), date(2026, 12, 23), grace_days=15)
    assert rate == {"ended": 4, "renewed": 2, "waiting": 1, "percent": 50}


def test_retention_keeps_members_paid_up_at_both_ends_of_the_month() -> None:
    kept, lost, joined = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    periods = [
        period(kept, date(2026, 11, 1), date(2027, 1, 31)),
        period(lost, date(2026, 9, 19), date(2026, 12, 18)),
        period(joined, date(2026, 12, 21), date(2027, 3, 20)),
    ]
    assert rules.retention(periods, date(2026, 12, 1), date(2026, 12, 23)) == {"at_start": 2, "kept": 1, "percent": 50}
    assert rules.retention([], date(2026, 12, 1), date(2026, 12, 23))["percent"] is None
    assert rules.members_on(periods, date(2026, 12, 23)) == 2


def test_new_members_count_first_plans_only_not_renewals_or_imports() -> None:
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    periods = [
        period(a, date(2026, 12, 21), date(2027, 3, 20)),
        period(b, date(2026, 12, 10), date(2027, 3, 9), source="renewal"),
        period(c, date(2026, 9, 19), date(2026, 12, 18), paid=date(2026, 12, 21), source="import"),
    ]
    assert rules.new_members(periods, date(2026, 12, 1), date(2026, 12, 23)) == 1


def test_money_leaves_out_voids_and_refunds_and_splits_by_method() -> None:
    m1, m2, m3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    payments = [
        {"member_id": m1, "amount_paise": 250_000, "refunded_paise": 0, "status": "confirmed", "method": "upi"},
        {"member_id": m2, "amount_paise": 250_000, "refunded_paise": 50_000, "status": "refunded", "method": "cash"},
        {"member_id": m3, "amount_paise": 250_000, "refunded_paise": 0, "status": "voided", "method": "cash"},
        {"member_id": m1, "amount_paise": 100_000, "refunded_paise": 100_000, "status": "refunded", "method": "cash"},
    ]
    assert rules.collected(payments) == 450_000
    assert rules.payers(payments) == {"members": 2, "amount_paise": 450_000}
    assert rules.by_method(payments) == [
        {"method": "upi", "amount_paise": 250_000, "payments": 1},
        {"method": "cash", "amount_paise": 200_000, "payments": 1},
    ]


def test_top_people_by_time_and_by_visits_with_ties_by_name() -> None:
    asha, bala, chitra = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    names = {asha: "Asha", bala: "Bala", chitra: "Chitra"}
    times = [
        VisitTime(asha, date(2026, 12, 21), 60),
        VisitTime(asha, date(2026, 12, 22), None),
        VisitTime(bala, date(2026, 12, 21), 90),
        VisitTime(chitra, date(2026, 12, 21), None),
        VisitTime(chitra, date(2026, 12, 22), None),
    ]
    by_time = rules.top_people(times, names, by="minutes", limit=10)
    assert [(r["name"], r["total_minutes"], r["visits"]) for r in by_time] == [("Bala", 90, 1), ("Asha", 60, 2)]
    by_visits = rules.top_people(times, names, by="visits", limit=2)
    assert [r["name"] for r in by_visits] == ["Asha", "Chitra"]
    summary = rules.visit_summary(times)
    assert summary == {
        "visits": 5,
        "visiting_members": 3,
        "average_visits": 1.7,
        "timed_visits": 2,
        "total_minutes": 150,
        "average_minutes": 75,
    }


def test_months_back_and_bounds_cross_the_year() -> None:
    assert rules.months_back(date(2027, 2, 14), 3) == [date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)]
    assert rules.month_bounds(date(2028, 2, 10)) == (date(2028, 2, 1), date(2028, 2, 29))
    assert rules.percent(2, 3) == 67 and rules.percent(1, 8) == 13 and rules.percent(0, 0) is None
