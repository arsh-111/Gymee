from typing import Any
from uuid import UUID

from sqlalchemy import text

from app import worker
from app.core.db import scoped_session
from app.core.jobs import job
from app.core.outbox import enqueue


def test_a_queued_job_runs_once_and_is_marked_done() -> None:
    calls: list[dict[str, Any]] = []

    @job("test.record")
    def record(gym_id: UUID | None, payload: dict[str, Any]) -> None:
        calls.append(payload)

    with scoped_session(scope="worker") as session:
        enqueue(session, "test.record", {"n": 1}, gym_id=None, dedupe_key="same")
        enqueue(session, "test.record", {"n": 1}, gym_id=None, dedupe_key="same")

    assert worker.run_waiting_jobs() == 1
    assert worker.run_waiting_jobs() == 0
    assert calls == [{"n": 1}]


def test_a_finished_job_forgets_its_details() -> None:
    @job("test.message")
    def message(gym_id: UUID | None, payload: dict[str, Any]) -> None:
        pass

    with scoped_session(scope="worker") as session:
        enqueue(session, "test.message", {"to_mobile": "+919800000099"}, gym_id=None)

    worker.run_waiting_jobs()
    with scoped_session(scope="worker") as session:
        row = session.execute(text("select payload, done_at from outbox")).one()
    assert row.done_at is not None and row.payload == {}


def test_a_failing_job_is_retried_later_not_lost() -> None:
    @job("test.fail")
    def fail(gym_id: UUID | None, payload: dict[str, Any]) -> None:
        raise RuntimeError("provider down")

    with scoped_session(scope="worker") as session:
        enqueue(session, "test.fail", {}, gym_id=None)

    worker.run_waiting_jobs()
    with scoped_session(scope="worker") as session:
        row = session.execute(
            text("select attempts, done_at, failed_at, available_at > now() as later from outbox")
        ).one()
    assert row.attempts == 1 and row.done_at is None and row.failed_at is None and row.later
