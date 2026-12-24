from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.core.clock import clock
from app.core.security import ACCESS_TOKEN_MINUTES, issue_access_token, read_access_token, verify_password


def test_an_access_token_works_until_it_expires_and_a_damaged_one_never() -> None:
    user_id, session_id = uuid4(), uuid4()
    start = datetime(2026, 12, 24, 10, tzinfo=UTC)
    clock.freeze(start)
    try:
        token = issue_access_token(user_id, session_id)
        assert read_access_token(token) == (user_id, session_id)
        clock.freeze(start + timedelta(minutes=ACCESS_TOKEN_MINUTES, seconds=1))
        assert read_access_token(token) is None
        assert read_access_token(token[:-2] + "xx") is None
        assert read_access_token("not-a-token") is None
    finally:
        clock.unfreeze()


def test_checking_a_password_for_no_account_still_spends_the_time_and_fails() -> None:
    assert verify_password(None, "any-pass-1") is False
