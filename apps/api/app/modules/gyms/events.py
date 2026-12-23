"""Facts other modules react to. Handlers register at import, so gyms never imports them."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session


@dataclass(frozen=True)
class InvitationAccepted:
    gym_id: UUID
    user_id: UUID
    role: str
    subject_id: UUID | None


InvitationHandler = Callable[[Session, InvitationAccepted], None]
_invitation_handlers: dict[str, list[InvitationHandler]] = {}


def on_invitation_accepted(role: str) -> Callable[[InvitationHandler], InvitationHandler]:
    def register(handler: InvitationHandler) -> InvitationHandler:
        _invitation_handlers.setdefault(role, []).append(handler)
        return handler

    return register


def publish_invitation_accepted(session: Session, event: InvitationAccepted) -> None:
    for handler in _invitation_handlers.get(event.role, []):
        handler(session, event)
