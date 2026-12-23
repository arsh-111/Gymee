"""Queue work for the worker inside the caller's transaction (B3)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.ids import new_id

_INSERT = (
    "INSERT INTO outbox (id, gym_id, kind, payload, dedupe_key, available_at)"
    " VALUES (:id, :gym_id, :kind, cast(:payload as jsonb), :dedupe_key, :available_at)"
)
_INSERT_DEDUPED = _INSERT + " ON CONFLICT (dedupe_key) DO NOTHING"


def enqueue(
    session: Session,
    kind: str,
    payload: dict[str, Any],
    *,
    gym_id: UUID | None,
    dedupe_key: str | None = None,
    available_at: datetime | None = None,
) -> None:
    """Save a job. With `dedupe_key`, queuing the same job twice keeps one (rule 4)."""
    # ON CONFLICT makes PostgreSQL apply the read policy to the new row, which a job
    # with no gym cannot pass, so the clause is used only when it is needed.
    session.execute(
        text(_INSERT_DEDUPED if dedupe_key else _INSERT),
        {
            "id": new_id(),
            "gym_id": gym_id,
            "kind": kind,
            "payload": _json(payload),
            "dedupe_key": dedupe_key,
            "available_at": available_at or clock.now(),
        },
    )


def _json(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, default=str)
