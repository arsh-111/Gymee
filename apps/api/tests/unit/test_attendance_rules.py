"""ATT-3, ATT-17 and the productivity rate (B9), written before the code that uses them."""

from datetime import date, datetime, time, timedelta

from app.modules.attendance.rules import (
    OpeningDays,
    Rate,
    classify,
    distance_m,
    is_open_at,
    productivity_rate,
)

SUNDAY_CLOSED = [OpeningDays(date(2026, 1, 1), (6,), time(6), time(22))]


def test_distance_between_two_points_is_in_metres() -> None:
    # About 111 metres per 0.001 degree of latitude.
    assert 105 < distance_m(18.5204, 73.8567, 18.5214, 73.8567) < 115
    assert distance_m(18.5204, 73.8567, 18.5204, 73.8567) == 0


def test_the_gym_is_closed_on_sundays_and_outside_opening_hours() -> None:
    monday = datetime(2026, 12, 21, 10, 0)
    assert is_open_at(monday, SUNDAY_CLOSED)
    assert not is_open_at(datetime(2026, 12, 27, 10, 0), SUNDAY_CLOSED)  # Sunday
    assert not is_open_at(monday.replace(hour=5, minute=59), SUNDAY_CLOSED)
    assert not is_open_at(monday.replace(hour=22, minute=0), SUNDAY_CLOSED)


def test_a_closing_day_change_applies_from_its_date() -> None:
    rules = [*SUNDAY_CLOSED, OpeningDays(date(2026, 12, 23), (5, 6), time(6), time(22))]
    saturday_before, saturday_after = datetime(2026, 12, 19, 10), datetime(2026, 12, 26, 10)
    assert is_open_at(saturday_before, rules)
    assert not is_open_at(saturday_after, rules)


def mon_to_sat(start: date, weeks: int) -> set[date]:
    return {start + timedelta(days=i) for i in range(weeks * 7) if (start + timedelta(days=i)).weekday() != 6}


def test_a_member_who_comes_every_day_from_monday_to_saturday_shows_100_percent() -> None:
    start = date(2026, 11, 2)  # A Monday.
    today = start + timedelta(days=27)
    rate = productivity_rate(mon_to_sat(start, 4), start, date(2027, 2, 1), today, SUNDAY_CLOSED, [])
    assert rate == Rate(visited_days=24, open_days=24, percent=100)


def test_48_visits_in_69_open_days_is_70_percent() -> None:
    start = date(2026, 9, 1)
    open_days = [start + timedelta(days=i) for i in range(90) if (start + timedelta(days=i)).weekday() != 6][:69]
    today = open_days[-1] + timedelta(days=1)
    rate = productivity_rate(set(open_days[:48]), start, date(2026, 12, 31), today, SUNDAY_CLOSED, [])
    assert rate is not None and (rate.visited_days, rate.open_days, rate.percent) == (48, 69, 70)


def test_frozen_days_leave_the_productivity_rate() -> None:
    start = date(2026, 11, 2)
    today = start + timedelta(days=13)  # Two weeks, 12 open days.
    first_week = {d for d in mon_to_sat(start, 1)}
    frozen = [(start + timedelta(days=7), start + timedelta(days=13))]
    rate = productivity_rate(first_week, start, date(2027, 2, 1), today, SUNDAY_CLOSED, frozen)
    assert rate == Rate(visited_days=6, open_days=6, percent=100)


def test_today_counts_only_once_the_member_has_visited() -> None:
    start = date(2026, 11, 2)
    assert productivity_rate(set(), start, date(2027, 2, 1), start, SUNDAY_CLOSED, []) is None, "too early to say"
    rate = productivity_rate({start}, start, date(2027, 2, 1), start, SUNDAY_CLOSED, [])
    assert rate == Rate(1, 1, 100)


def test_the_rate_stops_at_the_end_of_the_period() -> None:
    start, end = date(2026, 11, 2), date(2026, 11, 7)  # Monday to Saturday.
    rate = productivity_rate({start}, start, end, date(2026, 12, 20), SUNDAY_CLOSED, [])
    assert rate == Rate(1, 6, 17)


def test_members_are_regular_irregular_or_rarely_come() -> None:
    assert classify(60, regular=60, irregular=30) == "regular"
    assert classify(59, regular=60, irregular=30) == "irregular"
    assert classify(30, regular=60, irregular=30) == "irregular"
    assert classify(29, regular=60, irregular=30) == "rarely"


# --- APP-3 and DSH-5 -------------------------------------------------------------

from app.modules.attendance.rules import rate_summary, streak_weeks, weekly_average  # noqa: E402

MONDAY = date(2026, 12, 21)


def week_of(monday: date, count: int) -> set[date]:
    return {monday + timedelta(days=n) for n in range(count)}


def test_a_streak_counts_weeks_in_a_row_with_three_or_more_visits() -> None:
    days = (
        week_of(MONDAY - timedelta(weeks=3), 3)
        | week_of(MONDAY - timedelta(weeks=2), 4)
        | week_of(MONDAY - timedelta(weeks=1), 3)
    )
    # The current week has one visit so far: it neither counts nor breaks the streak (B9).
    assert streak_weeks(days | {MONDAY}, MONDAY + timedelta(days=2), min_visits=3) == 3
    # Once it reaches three, it counts.
    assert streak_weeks(days | week_of(MONDAY, 3), MONDAY + timedelta(days=2), min_visits=3) == 4


def test_a_week_with_two_visits_breaks_the_streak() -> None:
    days = (
        week_of(MONDAY - timedelta(weeks=3), 3)
        | week_of(MONDAY - timedelta(weeks=2), 2)
        | week_of(MONDAY - timedelta(weeks=1), 3)
    )
    assert streak_weeks(days, MONDAY, min_visits=3) == 1
    assert streak_weeks(set(), MONDAY, min_visits=3) == 0


def test_visits_per_week_averages_the_last_four_full_weeks_since_joining() -> None:
    days = week_of(MONDAY - timedelta(weeks=2), 4) | week_of(MONDAY - timedelta(weeks=1), 2) | {MONDAY}
    # Joined two weeks ago: two full weeks, 6 visits; this week's visit is not a full week.
    assert weekly_average(days, MONDAY + timedelta(days=3), since=MONDAY - timedelta(weeks=2)) == 3.0
    # Joined long ago: four full weeks, 6 visits.
    assert weekly_average(days, MONDAY + timedelta(days=3), since=date(2026, 1, 1)) == 1.5
    # No full week yet: too early to say.
    assert weekly_average({MONDAY}, MONDAY + timedelta(days=3), since=MONDAY) is None


def test_the_average_rate_and_groups_leave_out_members_too_early_to_say() -> None:
    summary = rate_summary([80, 60, 59, 30, 29, None], regular=60, irregular=30)
    assert summary == {"average_percent": 52, "regular": 2, "irregular": 2, "rarely": 1, "too_early": 1}
    assert rate_summary([None], regular=60, irregular=30)["average_percent"] is None
