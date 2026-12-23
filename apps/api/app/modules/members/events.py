"""Facts other modules react to. Handlers register at import, so members never imports them."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session


@dataclass(frozen=True)
class MemberLeft:
    """USR-8: the person left the gym from the app. Attendance cancels their QR code and
    card; later, billing cancels AutoPay and trainers end the engagement."""

    gym_id: UUID
    member_id: UUID
    user_id: UUID


MemberLeftHandler = Callable[[Session, MemberLeft], None]
_member_left_handlers: list[MemberLeftHandler] = []


def on_member_left(handler: MemberLeftHandler) -> MemberLeftHandler:
    _member_left_handlers.append(handler)
    return handler


def publish_member_left(session: Session, event: MemberLeft) -> None:
    for handler in _member_left_handlers:
        handler(session, event)
