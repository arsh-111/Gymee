from typing import Any
from uuid import UUID

from app.core.jobs import job, periodic
from app.modules.identity import service


@job("identity.send_message")
def send_message(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    service.send_message_job(payload)


@periodic("identity.delete_old_records", every_seconds=86400)
def delete_old_records() -> None:
    """Daily: security records older than SECURITY_RECORD_DAYS go (B11). Safe to repeat."""
    service.delete_old_records()
