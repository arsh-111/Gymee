"""Registry of background jobs and periodic tasks.

Kept apart from app/worker.py: the worker runs as `python -m app.worker` (module
`__main__`), so a registry inside it would be a different copy from the one modules
import.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

JobHandler = Callable[[UUID | None, dict[str, Any]], None]
JOB_HANDLERS: dict[str, JobHandler] = {}
PERIODIC_TASKS: list[tuple[str, int, Callable[[], None]]] = []


def job(kind: str) -> Callable[[JobHandler], JobHandler]:
    def register(handler: JobHandler) -> JobHandler:
        JOB_HANDLERS[kind] = handler
        return handler

    return register


def periodic(name: str, every_seconds: int) -> Callable[[Callable[[], None]], Callable[[], None]]:
    """Run `task` about every `every_seconds`. Tasks must be safe to run twice (rule 4)."""

    def register(task: Callable[[], None]) -> Callable[[], None]:
        if all(existing != name for existing, _, _ in PERIODIC_TASKS):
            PERIODIC_TASKS.append((name, every_seconds, task))
        return task

    return register
