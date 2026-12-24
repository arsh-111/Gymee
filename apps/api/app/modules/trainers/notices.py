"""WhatsApp notices to a member about their trainer (TRN-3, TRN-5, TRN-7, TRN-12, APP-6). Queued in
the caller's transaction and sent by the worker, never inside the request (B3)."""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.outbox import enqueue
from app.modules.gyms import service as gyms


def notify_member(
    session: Session,
    *,
    gym_id: UUID,
    member_id: UUID,
    mobile: str,
    name: str,
    template: str,
    params: dict[str, Any],
    dedupe_key: str,
    purpose: str = "account",
) -> None:
    """Queue one notice; the same `dedupe_key` is sent once however often it is queued."""
    enqueue(
        session,
        "trainers.notify",
        {
            "member_id": str(member_id),
            "to_mobile": mobile,
            "template": template,
            "params": {"name": name, "gym_name": gyms.get_gym(session, gym_id).name, **params},
            "dedupe_key": dedupe_key,
            "purpose": purpose,
        },
        gym_id=gym_id,
        dedupe_key=f"trainers:{dedupe_key}",
    )
