"""Time each owner screen for one sample gym, one call at a time, and count its queries.

Run after `make load-test` has filled gymee_load:
`docker compose run --rm loadtest python -m loadtest.profile`. Development only.
"""

import time
from datetime import date
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text

from app.core.context import ACCESS_COOKIE
from app.core.db import get_engine, scoped_session
from app.core.settings import get_settings
from app.main import app
from app.modules.identity import service as identity
from loadtest.generate import card_code


def sample_gym() -> tuple[str, Any, Any, str]:
    engine = create_engine(get_settings().DATABASE_MIGRATION_URL)
    with engine.connect() as connection:
        gym_id, owner_id = connection.execute(
            text(
                "SELECT g.id, r.user_id FROM gyms g JOIN gym_roles r ON r.gym_id = g.id AND r.role = 'owner'"
                " WHERE g.code = 'load-1'"
            )
        ).one()
        member_id = connection.execute(
            text("SELECT id FROM members WHERE gym_id = :g ORDER BY id LIMIT 1"), {"g": gym_id}
        ).scalar_one()
    engine.dispose()
    with scoped_session(user_id=owner_id) as session:
        access = identity.start_session(session, owner_id).access
    return str(gym_id), owner_id, member_id, access


def main() -> None:
    gym_id, _, member_id, access = sample_gym()
    queries = {"count": 0}

    @event.listens_for(get_engine(), "before_cursor_execute")
    def count(*_: object) -> None:
        queries["count"] += 1

    client = TestClient(app, headers={"X-Gym-Id": gym_id, "X-Requested-With": "gymee"})
    client.cookies.set(ACCESS_COOKIE, access)
    paths = {
        "owner home": "/api/v1/dashboard",
        "busy times": "/api/v1/dashboard/busy-times",
        "member list": "/api/v1/members",
        "member search": "/api/v1/members?q=Patil",
        "member page": f"/api/v1/members/{member_id}",
        "analytics": "/api/v1/analytics",
        "call list": "/api/v1/call-list",
        "payments this month": f"/api/v1/payments?from={date.today().replace(day=1).isoformat()}",
    }
    print(f"{'call':<22}{'status':>7}{'ms':>8}{'queries':>9}")
    for name, path in paths.items():
        client.get(path)  # warm
        queries["count"] = 0
        started = time.perf_counter()
        status = client.get(path).status_code
        print(f"{name:<22}{status:>7}{(time.perf_counter() - started) * 1000:>8.0f}{queries['count']:>9}")
    print(f"sample card code works: {card_code(member_id)[:5]}…")


if __name__ == "__main__":
    main()
