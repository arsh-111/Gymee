"""Append-only audit log (NFR-8). Other modules call `record` inside their transaction."""

import json
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.ids import new_id
from app.modules.audit.models import AuditEntry


def _plain(values: dict[str, Any] | None) -> dict[str, Any] | None:
    # Round-trip through JSON so dates, UUIDs and enums are stored as text.
    return None if values is None else json.loads(json.dumps(values, default=str))


def record(
    session: Session,
    *,
    gym_id: UUID | None,
    actor_user_id: UUID | None,
    action: str,
    entity: str,
    entity_id: UUID | str | None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    reason: str | None = None,
) -> None:
    """Add one audit entry. Never edits or deletes; the database forbids both."""
    session.add(
        AuditEntry(
            id=new_id(),
            gym_id=gym_id,
            actor_user_id=actor_user_id,
            action=action,
            entity=entity,
            entity_id=str(entity_id) if entity_id is not None else None,
            before=_plain(before),
            after=_plain(after),
            reason=reason,
            created_at=clock.now(),
        )
    )


def list_for_entity(session: Session, entity: str, entity_id: UUID | str) -> list[AuditEntry]:
    return list(
        session.scalars(
            select(AuditEntry)
            .where(AuditEntry.entity == entity, AuditEntry.entity_id == str(entity_id))
            .order_by(AuditEntry.created_at.desc())
        )
    )
