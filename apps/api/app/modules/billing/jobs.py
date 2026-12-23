from typing import Any
from uuid import UUID

from app.core.jobs import job
from app.modules.billing import service


@job("billing.send_receipt")
def send_receipt(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    service.send_receipt_job(gym_id, payload)
