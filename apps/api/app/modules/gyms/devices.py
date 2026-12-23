"""Entrance devices: add, list, cancel, and what each sync reports (AUTH-6, ATT-13, ATT-14).

Imported by other modules through gyms/service.py only.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError, not_found
from app.core.ids import new_id
from app.core.security import keyed_hash, new_token
from app.core.settings import get_settings
from app.modules.audit import service as audit
from app.modules.gyms.models import Device


def describe_device(device: Device) -> dict[str, Any]:
    offset = device.clock_offset_ms
    return {
        "id": device.id,
        "name": device.name,
        "status": device.status,
        "app_version": device.app_version,
        "last_sync_at": device.last_sync_at,
        "clock_offset_ms": offset,
        "is_clock_wrong": offset is not None and abs(offset) > get_settings().DEVICE_CLOCK_WARN_SECONDS * 1000,
        "pending_scans": device.pending_scans,
        "created_at": device.created_at,
        "cancelled_at": device.cancelled_at,
        "cancelled_by_name": device.cancelled_by_name,
    }


def list_devices(session: Session, gym_id: UUID) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(Device).where(Device.gym_id == gym_id).order_by(Device.status, Device.created_at.desc())
    )
    return [describe_device(d) for d in rows]


def add_device(session: Session, *, gym_id: UUID, actor_id: UUID, name: str) -> tuple[Device, str]:
    """The owner adds a device. Returns it and its sign-in token, which is shown once
    and never stored: only its hash is kept."""
    name = name.strip()
    if not name:
        raise AppError("name_required", "Give the device a name.", 422, "name")
    token = new_token()
    device = Device(
        id=new_id(),
        gym_id=gym_id,
        name=name,
        token_hash=keyed_hash(token),
        status="active",
        created_by=actor_id,
        created_at=clock.now(),
    )
    session.add(device)
    session.flush()
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="device.added",
        entity="device",
        entity_id=device.id,
        after={"name": name},
    )
    return device, token


def cancel_device(session: Session, *, gym_id: UUID, actor_id: UUID, actor_name: str, device_id: UUID) -> Device:
    """ATT-14: a lost device stops syncing at once; it erases its member list the next
    time it connects. Doing it twice changes nothing."""
    device = session.get(Device, device_id, with_for_update=True)
    if device is None or device.gym_id != gym_id:
        raise not_found("device")
    if device.status == "cancelled":
        return device
    device.status, device.cancelled_at, device.cancelled_by_name = "cancelled", clock.now(), actor_name
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="device.cancelled",
        entity="device",
        entity_id=device.id,
        before={"name": device.name, "status": "active"},
        after={"status": "cancelled"},
    )
    return device


def record_device_sync(
    session: Session,
    *,
    device_id: UUID,
    device_time: datetime | None,
    app_version: str | None,
    pending_scans: int | None,
) -> int:
    """ATT-13 and B8 "wrong clock": note the sync, and return the server's time minus the
    device's in milliseconds, which the device adds to its own clock for scan times."""
    device = session.get(Device, device_id)
    assert device is not None  # The caller signed in as this device a moment ago.
    now = clock.now()
    offset = round((now - device_time).total_seconds() * 1000) if device_time else 0
    device.last_sync_at, device.clock_offset_ms = now, offset
    if app_version is not None:
        device.app_version = app_version[:40]
    if pending_scans is not None:
        device.pending_scans = max(0, pending_scans)
    return offset
