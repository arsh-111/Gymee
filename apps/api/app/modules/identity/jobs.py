from typing import Any
from uuid import UUID

from app.core.jobs import job
from app.modules.identity import service


@job("identity.send_code")
def send_code(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    service.send_code_job(payload)
