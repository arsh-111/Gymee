"""Request limits kept in PostgreSQL (NFR-6), so every API copy shares them."""

from datetime import timedelta

from sqlalchemy import text

from app.core.clock import clock
from app.core.db import scoped_session
from app.core.errors import AppError
from app.core.security import keyed_hash


def hit(bucket: str, key: str, limit: int, window: timedelta) -> None:
    """Record one try and raise 429 once `limit` tries fall inside `window`.

    Runs in its own transaction so the try is counted even when the request fails.
    """
    key_hash = keyed_hash(f"{bucket}:{key}")
    now = clock.now()
    with scoped_session() as session:
        recent = session.execute(
            text(
                "SELECT count(*) FROM rate_limit_hits"
                " WHERE bucket = :bucket AND key_hash = :key AND created_at > :since"
            ),
            {"bucket": bucket, "key": key_hash, "since": now - window},
        ).scalar_one()
        if recent >= limit:
            raise AppError("too_many_attempts", "Too many tries. Please wait and try again.", 429)
        session.execute(
            text("INSERT INTO rate_limit_hits (bucket, key_hash, created_at) VALUES (:b, :k, :now)"),
            {"b": bucket, "k": key_hash, "now": now},
        )


def count(bucket: str, key: str, window: timedelta) -> int:
    with scoped_session() as session:
        return int(
            session.execute(
                text(
                    "SELECT count(*) FROM rate_limit_hits"
                    " WHERE bucket = :bucket AND key_hash = :key AND created_at > :since"
                ),
                {
                    "bucket": bucket,
                    "key": keyed_hash(f"{bucket}:{key}"),
                    "since": clock.now() - window,
                },
            ).scalar_one()
        )


def clear(bucket: str, key: str) -> None:
    with scoped_session() as session:
        session.execute(
            text("DELETE FROM rate_limit_hits WHERE bucket = :bucket AND key_hash = :key"),
            {"bucket": bucket, "key": keyed_hash(f"{bucket}:{key}")},
        )
