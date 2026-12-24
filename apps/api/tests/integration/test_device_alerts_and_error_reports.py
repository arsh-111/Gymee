"""NFR-9 and Part A "Watch it": the team hears about silent devices, scans waiting and
wrong clocks; error reports carry no coordinates (B8, ATT-20)."""

from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
import sentry_sdk
from sentry_sdk.transport import Transport

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.monitoring import start_error_tracking
from app.modules.attendance import service as attendance_service
from app.modules.attendance.jobs import watch_all_devices
from app.modules.attendance.watch import watch_devices
from tests.factories import GymWorld, add_member, client, deliver_messages, pay, today_iso
from tests.integration.test_attendance import NEAR, as_member, located_gym, member_account
from tests.integration.test_entrance import WEDNESDAY, add_device, at, ready_gym


def watch(gym: GymWorld) -> list[str]:
    with scoped_session(gym_id=gym.gym_id) as session:
        return watch_devices(session, gym.gym_id)


def alerts(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("alert:")]


def test_a_device_silent_for_half_an_hour_while_the_gym_is_open_raises_one_alert(
    caplog: pytest.LogCaptureFixture,
) -> None:
    gym = ready_gym()
    device, device_id = add_device(gym)
    device.get("/api/v1/sync/members", params={"device_time": clock.now().isoformat()})
    at(WEDNESDAY, 10, 25)
    assert watch(gym) == [], "25 minutes is not yet silent"
    at(WEDNESDAY, 10, 31)
    watch_all_devices()  # the worker's task, over every gym
    assert watch(gym) == [], "raised once a day, not every check"
    [raised] = alerts(caplog)
    assert str(device_id) in raised and "31 minutes" in raised and "Entrance phone" in raised


def test_a_quiet_device_raises_nothing_while_the_gym_is_closed(caplog: pytest.LogCaptureFixture) -> None:
    gym = ready_gym()
    device, _ = add_device(gym)
    device.get("/api/v1/sync/members", params={"device_time": clock.now().isoformat()})
    at(WEDNESDAY, 23, 30)
    assert watch(gym) == [], "closed at 22:00"
    at(WEDNESDAY + timedelta(days=4), 11)
    assert watch(gym) == [], "closed on Sundays"
    at(WEDNESDAY + timedelta(days=5), 6, 45)
    assert watch(gym) == ["silent"], "open again on Monday morning"
    assert len(alerts(caplog)) == 1


def test_scans_waiting_for_a_day_and_a_wrong_clock_raise_alerts_at_any_hour(
    caplog: pytest.LogCaptureFixture,
) -> None:
    gym = ready_gym()
    device, _ = add_device(gym)
    slow_clock = clock.now() - timedelta(minutes=5)
    device.get("/api/v1/sync/members", params={"device_time": slow_clock.isoformat(), "pending_scans": 4})
    assert watch(gym) == ["clock_wrong"]
    at(WEDNESDAY + timedelta(days=1), 23)
    assert watch(gym) == ["scans_waiting", "clock_wrong"], "a new day: the clock is still wrong"
    assert any("4 scans waiting" in message for message in alerts(caplog))


def test_a_cancelled_device_raises_no_alerts() -> None:
    gym = ready_gym()
    _, device_id = add_device(gym)
    assert client(gym.owner_id).post(f"/api/v1/gym/devices/{device_id}/cancel").status_code == 200
    at(WEDNESDAY, 18)
    assert watch(gym) == []


class CapturedReports(Transport):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[bytes] = []

    def capture_envelope(self, envelope: Any) -> None:
        self.sent.append(envelope.serialize())


def test_a_payment_message_that_whatsapp_refuses_raises_one_alert_a_day(caplog: pytest.LogCaptureFixture) -> None:
    gym = ready_gym()
    for mobile in ("+919822200000", "+919822210000"):  # the fake refuses numbers ending 0000
        member = add_member(gym, mobile=mobile, starts_on=today_iso())
        pay(gym, member["id"])
    deliver_messages()
    [raised] = alerts(caplog)
    assert f"payment messages are failing for gym {gym.gym_id}" in raised
    assert "+91982220" not in raised, "the alert names the gym, not the member"


def test_an_error_during_a_location_check_in_is_reported_without_coordinates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gym = located_gym()
    _, user_id = member_account(gym)

    def broken_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        raise ValueError(f"bad reading {lat1}, {lon1}")

    monkeypatch.setattr(attendance_service.rules, "distance_m", broken_distance)
    reports = CapturedReports()
    assert start_error_tracking("api", dsn="https://key@errors.invalid/1", transport=reports)
    try:
        with pytest.raises(ValueError):
            as_member(gym, user_id).post("/api/v1/visits/location", json=NEAR, headers={"Idempotency-Key": "broken-1"})
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_client().close()
    sent = b"".join(reports.sent).decode()
    assert "ValueError" in sent, "the error was reported"
    for digits in ("18.5205123", "73.8568456", "5205123", "8568456"):
        assert digits not in sent, f"{digits} reached the error report"
    assert UUID(str(user_id)).hex not in sent.replace("-", ""), "no user id either"
