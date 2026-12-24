from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session
from starlette.types import Message, Receive, Scope, Send

from app.main import app
from tests.factories import next_mobile


def test_health_reports_ok_when_database_answers() -> None:
    response = TestClient(app).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_route_uses_the_shared_error_shape() -> None:
    response = TestClient(app).get("/api/v1/no-such-thing")
    body = response.json()
    assert response.status_code == 404
    assert set(body) == {"code", "message", "field", "request_id"}
    assert body["code"] == "not_found"


def test_a_write_is_committed_before_its_answer_is_sent() -> None:
    """A client that reads right after a success must see its write, and a commit that
    fails must not follow a success already sent (rule 9)."""
    order: list[str] = []

    async def noting_answers(scope: Scope, receive: Receive, send: Send) -> None:
        async def send_and_note(message: Message) -> None:
            if message["type"] == "http.response.start":
                order.append("answer")
            await send(message)

        await app(scope, receive, send_and_note)

    def note_commit(session: Session) -> None:
        order.append("commit")

    event.listen(Session, "after_commit", note_commit)
    try:
        response = TestClient(noting_answers).post(
            "/api/v1/auth/otp/request",
            json={"mobile": next_mobile(), "purpose": "login"},
            headers={"X-Requested-With": "gymee"},
        )
    finally:
        event.remove(Session, "after_commit", note_commit)
    assert response.status_code == 202, response.text
    assert "commit" in order
    assert order[-1] == "answer", order
