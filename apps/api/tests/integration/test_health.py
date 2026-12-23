from fastapi.testclient import TestClient

from app.main import app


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
