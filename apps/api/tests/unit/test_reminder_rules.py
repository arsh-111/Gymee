"""MSG-1, MSG-2, MSG-4 rules, written before the code that uses them."""

from datetime import UTC, date, datetime

from app.modules.messages.rules import next_send_time
from app.modules.reminders.rules import Reminder, reminders_due

IST = "Asia/Kolkata"


def at(hour: int, minute: int = 0, day: int = 23) -> datetime:
    """A moment in India, as UTC."""
    from zoneinfo import ZoneInfo

    return datetime(2026, 12, day, hour, minute, tzinfo=ZoneInfo(IST)).astimezone(UTC)


def test_messages_inside_sending_hours_go_now() -> None:
    assert next_send_time(at(10), IST, 9, 20) == at(10)
    assert next_send_time(at(9), IST, 9, 20) == at(9)


def test_messages_before_9_am_wait_until_9() -> None:
    assert next_send_time(at(6, 30), IST, 9, 20) == at(9)


def test_messages_at_or_after_8_pm_wait_until_9_the_next_morning() -> None:
    assert next_send_time(at(20), IST, 9, 20) == at(9, day=24)
    assert next_send_time(at(23, 59), IST, 9, 20) == at(9, day=24)


END = date(2027, 3, 22)


def test_reminders_go_7_and_3_days_before_and_on_the_due_date() -> None:
    assert reminders_due(date(2027, 3, 15), END, [7, 3, 0], overdue_after=3) == [Reminder("before", 7)]
    assert reminders_due(date(2027, 3, 19), END, [7, 3, 0], overdue_after=3) == [Reminder("before", 3)]
    assert reminders_due(date(2027, 3, 22), END, [7, 3, 0], overdue_after=3) == [Reminder("due", 0)]
    assert reminders_due(date(2027, 3, 17), END, [7, 3, 0], overdue_after=3) == []


def test_one_overdue_message_goes_3_days_after_the_due_date() -> None:
    assert reminders_due(date(2027, 3, 25), END, [7, 3, 0], overdue_after=3) == [Reminder("overdue", -3)]
    assert reminders_due(date(2027, 3, 28), END, [7, 3, 0], overdue_after=3) == []


def test_a_reminder_missed_yesterday_is_still_sent_today_but_not_later() -> None:
    assert reminders_due(date(2027, 3, 16), END, [7, 3, 0], overdue_after=3) == [Reminder("before", 7)]
    assert reminders_due(date(2027, 3, 17), END, [7, 3, 0], overdue_after=3) == []


def test_the_owner_can_change_the_days() -> None:
    assert reminders_due(date(2027, 3, 12), END, [10, 1], overdue_after=3) == [Reminder("before", 10)]
