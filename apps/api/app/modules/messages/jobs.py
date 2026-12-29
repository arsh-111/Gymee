from typing import Any
from uuid import UUID

from app.core.db import new_session
from app.core.jobs import job, periodic
from app.core.logging import get_logger
from app.core.settings import get_settings
from app.integrations.messaging import OutgoingMessage
from app.modules.gyms import service as gyms
from app.modules.messages import service as messages

log = get_logger(__name__)


@job("messages.notify_member")
def notify_member(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    """Send a queued notice once (rule 4); a refusal raises so the job retries."""
    assert gym_id is not None
    delivery = messages.Delivery(
        member_id=UUID(payload["member_id"]),
        message=OutgoingMessage(payload["to_mobile"], payload["template"], dict(payload["params"])),
        # Receipts are payment messages (Part A).
        purpose=payload["purpose"],
        dedupe_key=payload["dedupe_key"],
    )
    if messages.deliver(gym_id, delivery) == "failed":
        raise RuntimeError("notice not sent")


@periodic("messages.send_sms_fallbacks", every_seconds=60)
def send_sms_fallbacks() -> None:
    """MSG-6, every minute while SMS fallback is on. One gym failing does not stop the rest."""
    if not get_settings().FEATURE_SMS_FALLBACK:
        return
    with new_session() as session:
        # GYM-6: a paused or removed gym gets no messages or alerts.
        gym_ids = gyms.gym_ids_in_service(session)
    for gym_id in gym_ids:
        try:
            messages.send_sms_fallbacks(gym_id)
        except Exception:
            log.exception("SMS fallback failed for gym %s", gym_id)
