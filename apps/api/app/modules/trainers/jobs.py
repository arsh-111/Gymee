from typing import Any
from uuid import UUID

from app.core.jobs import job
from app.integrations.messaging import OutgoingMessage
from app.modules.messages import service as messages


@job("trainers.notify")
def notify(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    """Send a queued trainer notice once (rule 4); a refusal raises so the job retries."""
    assert gym_id is not None
    delivery = messages.Delivery(
        member_id=UUID(payload["member_id"]),
        message=OutgoingMessage(payload["to_mobile"], payload["template"], dict(payload["params"])),
        # Receipts are payment messages (Part A); older queued notices have no purpose.
        purpose=payload.get("purpose", "account"),
        dedupe_key=payload["dedupe_key"],
    )
    if messages.deliver(gym_id, delivery) == "failed":
        raise RuntimeError("trainer notice not sent")
