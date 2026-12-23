from typing import Any
from uuid import UUID

from app.core.jobs import job
from app.modules.gyms import service


@job("gyms.send_invitation")
def send_invitation(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    service.send_invitation_job(gym_id, payload)
