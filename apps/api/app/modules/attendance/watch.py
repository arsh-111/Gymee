"""Team alerts about entrance devices (NFR-9, Part A "Watch it")."""

from datetime import timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.monitoring import alert
from app.core.settings import get_settings
from app.modules.attendance import rules
from app.modules.attendance.service import opening_days
from app.modules.gyms import service as gyms


def watch_devices(session: Session, gym_id: UUID) -> list[str]:
    """Raise an alert for each active device of one gym that is silent while the gym is
    open, has had scans waiting for a day, or has a wrong clock. Returns the alerts raised
    now; one already raised today is not raised again. Changes nothing in the database."""
    settings = get_settings()
    now = clock.now()
    gym = gyms.get_gym(session, gym_id)
    is_open = rules.is_open_at(
        now.astimezone(ZoneInfo(gym.timezone)).replace(tzinfo=None), opening_days(session, gym_id)
    )
    raised = []
    for device in gyms.list_devices(session, gym_id):
        if device["status"] != "active":
            continue
        last_heard_at = device["last_sync_at"] or device["created_at"]
        health = rules.DeviceHealth(last_heard_at, device["pending_scans"] or 0, device["clock_offset_ms"])
        problems = rules.device_problems(
            health,
            now,
            is_open=is_open,
            silent_after=timedelta(minutes=settings.DEVICE_SILENT_ALERT_MINUTES),
            waiting_after=timedelta(hours=settings.DEVICE_WAITING_ALERT_HOURS),
            clock_limit_ms=settings.DEVICE_CLOCK_WARN_SECONDS * 1000,
        )
        where = f"entrance device {device['name']!r} ({device['id']}) of {gym.name!r} ({gym_id})"
        details = {
            "silent": f"{where} has not been heard from for {int((now - last_heard_at).total_seconds() // 60)}"
            " minutes while the gym is open",
            "scans_waiting": f"{where} last reported {health.pending_scans} scans waiting, at {last_heard_at}",
            "clock_wrong": f"{where} has a clock {abs(health.clock_offset_ms or 0) // 1000} seconds out",
        }
        raised += [p for p in problems if alert(f"device:{p}:{device['id']}", details[p])]
    return raised
