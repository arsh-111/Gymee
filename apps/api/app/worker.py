"""Background worker: runs queued jobs and the periodic schedule.

Every job and every periodic task must be safe to run twice (CLAUDE.md rule 4): a job
can run again if the worker stops after the work but before marking it done.
"""

import time
from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.logging import configure_logging, get_logger
from app.core.settings import get_settings

log = get_logger("worker")

JobHandler = Callable[[UUID | None, dict[str, Any]], None]
JOB_HANDLERS: dict[str, JobHandler] = {}
PERIODIC_TASKS: list[tuple[str, int, Callable[[], None]]] = []

MAX_ATTEMPTS = 8
BATCH_SIZE = 20


def job(kind: str) -> Callable[[JobHandler], JobHandler]:
    def register(handler: JobHandler) -> JobHandler:
        JOB_HANDLERS[kind] = handler
        return handler

    return register


def periodic(name: str, every_seconds: int) -> Callable[[Callable[[], None]], Callable[[], None]]:
    def register(task: Callable[[], None]) -> Callable[[], None]:
        PERIODIC_TASKS.append((name, every_seconds, task))
        return task

    return register


def retry_delay(attempts: int) -> timedelta:
    """10 s, 20 s, 40 s … capped at one hour."""
    return timedelta(seconds=min(3600, 10 * 2 ** max(0, attempts - 1)))


def run_waiting_jobs() -> int:
    """Run up to one batch of due jobs. Returns how many were attempted."""
    with scoped_session(scope="worker") as session:
        # SKIP LOCKED lets several workers share the queue without taking the same job.
        rows = session.execute(
            text(
                "SELECT id, gym_id, kind, payload, attempts FROM outbox"
                " WHERE done_at IS NULL AND failed_at IS NULL AND available_at <= :now"
                " ORDER BY available_at LIMIT :limit FOR UPDATE SKIP LOCKED"
            ),
            {"now": clock.now(), "limit": BATCH_SIZE},
        ).all()
        for row in rows:
            _run_one(session, row.id, row.gym_id, row.kind, row.payload, row.attempts)
        return len(rows)


def _run_one(
    session: Any,
    job_id: UUID,
    gym_id: UUID | None,
    kind: str,
    payload: dict[str, Any],
    attempts: int,
) -> None:
    handler = JOB_HANDLERS.get(kind)
    try:
        if handler is None:
            raise LookupError(f"no handler for job kind {kind}")
        handler(gym_id, payload)
    except Exception as exc:
        attempts += 1
        failed = attempts >= MAX_ATTEMPTS
        # NFR-9: a job that keeps failing is logged at error level so alerts fire.
        (log.error if failed else log.warning)(
            "job %s (%s) failed, attempt %s: %s", job_id, kind, attempts, exc
        )
        session.execute(
            text(
                "UPDATE outbox SET attempts = :attempts, last_error = :error,"
                " available_at = :next, failed_at = CASE WHEN :failed THEN :now END WHERE id = :id"
            ),
            {
                "attempts": attempts,
                "error": str(exc)[:500],
                "next": clock.now() + retry_delay(attempts),
                "failed": failed,
                "now": clock.now(),
                "id": job_id,
            },
        )
        return
    session.execute(
        text("UPDATE outbox SET done_at = :now WHERE id = :id"), {"now": clock.now(), "id": job_id}
    )


def run_due_periodic_tasks(last_run: dict[str, float]) -> None:
    now = time.monotonic()
    for name, every, task in PERIODIC_TASKS:
        if now - last_run.get(name, -1e9) < every:
            continue
        last_run[name] = now
        try:
            task()
        except Exception:
            log.exception("periodic task %s failed", name)


def load_handlers() -> None:
    """Import modules that register jobs. Kept here so the API never imports the worker."""
    from app.modules import jobs_registry  # noqa: F401


def main() -> None:
    configure_logging(get_settings().LOG_LEVEL)
    load_handlers()
    log.info(
        "worker started with %s job kinds and %s periodic tasks",
        len(JOB_HANDLERS),
        len(PERIODIC_TASKS),
    )
    last_run: dict[str, float] = {}
    while True:
        try:
            ran = run_waiting_jobs()
            run_due_periodic_tasks(last_run)
        except Exception as exc:
            # Usually the database is down or not migrated yet: say so briefly and back off.
            log.error("worker loop error: %s", str(exc).splitlines()[0])
            time.sleep(10)
            continue
        if not ran:
            time.sleep(2)


if __name__ == "__main__":
    main()
