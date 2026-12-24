from datetime import UTC, datetime, timedelta

import pytest

from app.core.clock import clock
from app.core.monitoring import alert, clean_report
from app.modules.attendance.rules import DeviceHealth, device_problems

NOW = datetime(2026, 12, 23, 6, 0, tzinfo=UTC)


def problems(last_heard_minutes_ago: float, *, is_open: bool = True, pending: int = 0, offset_ms: int = 0) -> list[str]:
    health = DeviceHealth(NOW - timedelta(minutes=last_heard_minutes_ago), pending, offset_ms)
    return device_problems(
        health,
        NOW,
        is_open=is_open,
        silent_after=timedelta(minutes=30),
        waiting_after=timedelta(hours=24),
        clock_limit_ms=120_000,
    )


def test_a_device_silent_for_over_30_minutes_is_a_problem_only_while_the_gym_is_open() -> None:
    assert problems(29) == []
    assert problems(31) == ["silent"]
    assert problems(31, is_open=False) == []


def test_scans_waiting_a_day_and_a_clock_over_two_minutes_out_are_problems_at_any_hour() -> None:
    assert problems(24 * 60 + 1, is_open=False, pending=3) == ["scans_waiting"]
    assert problems(24 * 60 + 1, is_open=False, pending=0) == []
    assert problems(1, offset_ms=-120_001) == ["clock_wrong"]
    assert problems(1, offset_ms=120_000) == []


def test_error_reports_never_contain_coordinates_mobiles_codes_or_request_bodies() -> None:
    report = {
        "event_id": "8763451234abcdef8763451234abcdef",
        "timestamp": "2026-12-23T06:00:00.123456Z",
        "message": "check-in failed at 18.5205123, 73.8568456 for +919876543210",
        "logentry": {"message": "job %s failed: %s", "params": ["send", "otp=482913"], "formatted": "code: 482913"},
        "exception": {"values": [{"type": "ValueError", "value": "bad latitude 18.5205123"}]},
        "request": {
            "method": "POST",
            "url": "https://gym.example/api/v1/visits/location?lat=18.5205123",
            "data": {"latitude": 18.5205123},
            "cookies": {"access_token": "secret"},
            "headers": {"Cookie": "access_token=secret"},
        },
        "breadcrumbs": {"values": [{"message": "sent to 9876543210", "timestamp": "2026-12-23T05:59:59.654321Z"}]},
        "extra": {"note": "mobile 9876543210"},
        "user": {"ip_address": "10.0.0.1"},
    }
    cleaned = str(clean_report(report))
    for secret in ("18.5205123", "73.8568456", "9876543210", "482913", "secret", "10.0.0.1"):
        assert secret not in cleaned, secret
    assert report["request"] == {"method": "POST", "url": "https://gym.example/api/v1/visits/location"}
    assert report["event_id"] == "8763451234abcdef8763451234abcdef", "ids are left alone"
    assert report["timestamp"] == "2026-12-23T06:00:00.123456Z", "times are left alone"


def test_an_alert_is_raised_once_a_day_for_the_same_subject(caplog: pytest.LogCaptureFixture) -> None:
    clock.freeze(NOW)
    assert alert("test:silent:one", "device one is silent") is True
    assert alert("test:silent:one", "device one is silent") is False
    assert alert("test:silent:two", "device two is silent") is True
    clock.freeze(NOW + timedelta(days=1))
    assert alert("test:silent:one", "device one is silent") is True
    raised = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
    assert raised == ["alert: device one is silent", "alert: device two is silent", "alert: device one is silent"]
