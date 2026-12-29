"""USR-15, Part A "Privacy": a person's data download and account deletion.

Each module adds its own part. They register at import (like gyms events), so identity
never imports them and the modules stay apart.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

Exporter = Callable[[Session, UUID], Any]
Eraser = Callable[[Session, UUID], None]
Blocker = Callable[[Session, UUID], None]

_exporters: dict[str, Exporter] = {}
_erasers: list[Eraser] = []
_health_erasers: list[Eraser] = []
_blockers: list[Blocker] = []


def exports(section: str) -> Callable[[Exporter], Exporter]:
    """Register what a module adds to the download, under one section name."""

    def register(exporter: Exporter) -> Exporter:
        _exporters[section] = exporter
        return exporter

    return register


def erases(eraser: Eraser) -> Eraser:
    """Register what a module erases when the person deletes their account."""
    _erasers.append(eraser)
    return eraser


def erases_health_answers(eraser: Eraser) -> Eraser:
    """Register the health answers a module erases when the person withdraws that consent."""
    _health_erasers.append(eraser)
    return eraser


def blocks_deletion(blocker: Blocker) -> Blocker:
    """Register a check that raises when the account cannot be deleted yet."""
    _blockers.append(blocker)
    return blocker


def collect(session: Session, user_id: UUID) -> dict[str, Any]:
    return {section: exporter(session, user_id) for section, exporter in sorted(_exporters.items())}


def check_deletion_allowed(session: Session, user_id: UUID) -> None:
    for blocker in _blockers:
        blocker(session, user_id)


def erase_everywhere(session: Session, user_id: UUID) -> None:
    for eraser in _erasers:
        eraser(session, user_id)


def erase_health_answers(session: Session, user_id: UUID) -> None:
    for eraser in _health_erasers:
        eraser(session, user_id)
