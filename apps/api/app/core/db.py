"""Database engine and per-request scope.

Row-level security (B4) reads `app.gym_id`, `app.user_id` and `app.scope` from the
transaction. They are set with `set_config(..., true)`, the function form of SET LOCAL,
so they vanish when the transaction ends and can never leak into the next request
that reuses the pooled connection.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Literal
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.settings import get_settings

Scope = Literal["", "worker", "platform", "device"]


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine, _session_factory
    if _engine is None:
        _engine = create_engine(get_settings().DATABASE_URL, pool_pre_ping=True, pool_size=10)
        _session_factory = sessionmaker(_engine, expire_on_commit=False, autoflush=True)
    return _engine


def new_session() -> Session:
    get_engine()
    assert _session_factory is not None
    return _session_factory()


def set_scope(
    session: Session,
    *,
    gym_id: UUID | None = None,
    user_id: UUID | None = None,
    scope: Scope = "",
) -> None:
    """Set who this transaction acts for. With neither id set, gym and personal tables
    return no rows."""
    session.execute(
        text(
            "select set_config('app.gym_id', :gym_id, true),"
            " set_config('app.user_id', :user_id, true),"
            " set_config('app.scope', :scope, true)"
        ),
        {
            "gym_id": str(gym_id) if gym_id else "",
            "user_id": str(user_id) if user_id else "",
            "scope": scope,
        },
    )


@contextmanager
def acting_as_user(session: Session, user_id: UUID) -> Iterator[None]:
    """Read one person's own rows, then return to the previous scope. Used by sign-in
    and invitation steps after the person has proved who they are."""
    previous = session.execute(
        text(
            "select current_setting('app.gym_id', true), current_setting('app.user_id', true),"
            " current_setting('app.scope', true)"
        )
    ).one()
    session.execute(text("select set_config('app.user_id', :u, true)"), {"u": str(user_id)})
    try:
        yield
    finally:
        session.execute(
            text(
                "select set_config('app.gym_id', :g, true), set_config('app.user_id', :u, true),"
                " set_config('app.scope', :s, true)"
            ),
            {"g": previous[0] or "", "u": previous[1] or "", "s": previous[2] or ""},
        )


@contextmanager
def scoped_session(*, gym_id: UUID | None = None, user_id: UUID | None = None, scope: Scope = "") -> Iterator[Session]:
    """One transaction for background work. Commits on success, rolls back on error."""
    session = new_session()
    try:
        with session.begin():
            set_scope(session, gym_id=gym_id, user_id=user_id, scope=scope)
            yield session
    finally:
        session.close()
