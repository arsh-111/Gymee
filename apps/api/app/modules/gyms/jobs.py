from typing import Any
from uuid import UUID

from app.core.db import scoped_session
from app.core.jobs import job, periodic
from app.core.logging import get_logger
from app.modules.gyms import service

log = get_logger(__name__)


@job("gyms.send_invitation")
def send_invitation(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    service.send_invitation_job(gym_id, payload)


@periodic("gyms.resume_ended_pauses", every_seconds=900)
def resume_ended_pauses() -> None:
    """GYM-6: every 15 minutes, so a pause ends soon after the gym's day starts."""
    with scoped_session() as session:
        count = service.resume_ended_pauses(session)
    if count:
        log.info("lifted %s ended gym pauses", count)
