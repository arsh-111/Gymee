from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text

from app import worker
from app.core.clock import clock
from app.core.db import scoped_session
from app.core.jobs import job
from app.core.outbox import enqueue
from app.modules.identity.jobs import delete_old_records
from tests.factories import client, latest_code, next_mobile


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


def test_security_records_go_after_a_year_and_not_before() -> None:
    def left() -> list[int]:
        with scoped_session(scope="worker") as session:
            # Ended sign-ins are all the worker can see of sessions.
            tables = ("otp_codes", "rate_limit_hits", "outbox", "sessions")
            return [session.execute(text(f"select count(*) from {t}")).scalar_one() for t in tables]

    def sign_up() -> None:
        mobile, web = next_mobile(), client()
        web.post("/api/v1/auth/otp/request", json={"mobile": mobile, "purpose": "signup"})
        body = {"mobile": mobile, "name": "New Person", "date_of_birth": "1990-01-01", "accepted_notice": True}
        signed_up = web.post("/api/v1/auth/signup", json={**body, "code": latest_code(mobile)})
        assert signed_up.status_code == 200, signed_up.text

    start = clock.now()
    clock.freeze(start - timedelta(days=500))
    sign_up()
    clock.freeze(start - timedelta(days=200))
    sign_up()
    clock.freeze(start)
    before = left()
    assert min(before) >= 2

    delete_old_records()
    assert left() == [count // 2 for count in before]
    delete_old_records()
    assert left() == [count // 2 for count in before]


def test_a_code_or_parents_link_that_could_not_be_sent_is_forgotten_after_three_days() -> None:
    def details_kept(days_after_failing: int) -> dict[str, bool]:
        failed_at = clock.now() - timedelta(days=days_after_failing)
        with scoped_session(scope="worker") as session:
            session.execute(text("update outbox set failed_at = :at"), {"at": failed_at})
        delete_old_records()
        with scoped_session(scope="worker") as session:
            return {row.kind: row.payload != {} for row in session.execute(text("select kind, payload from outbox"))}

    with scoped_session(scope="worker") as session:
        enqueue(session, "identity.send_message", {"params": "a child's name"}, gym_id=None)
        enqueue(session, "messages.send", {"message_id": "a receipt"}, gym_id=None)

    assert details_kept(2) == {"identity.send_message": True, "messages.send": True}
    # A receipt can still be sent once the cause is fixed (docs/runbooks/alerts.md).
    assert details_kept(4) == {"identity.send_message": False, "messages.send": True}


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
