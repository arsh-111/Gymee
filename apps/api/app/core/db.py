"""Database engine and per-request scope.

Row-level security (B4) reads `app.gym_id`, `app.user_id` and `app.scope` from the
transaction. They are set with `set_config(..., true)`, the function form of SET LOCAL,
so they vanish when the transaction ends and can never leak into the next request
that reuses the pooled connection.
"""

from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from typing import Literal
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.settings import get_settings

# reviewer: a qualified trainer approving library exercises (EXL-8); reads waiting ones.
Scope = Literal["", "worker", "platform", "device", "reviewer"]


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
def _acting_with(session: Session, setting: str, value: UUID) -> Iterator[None]:
    """Set one scope value for a few statements, then put back the previous scope."""
    previous = session.execute(
        text(
            "select current_setting('app.gym_id', true), current_setting('app.user_id', true),"
            " current_setting('app.scope', true)"
        )
    ).one()
    session.execute(text("select set_config(:name, :value, true)"), {"name": setting, "value": str(value)})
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


def acting_as_user(session: Session, user_id: UUID) -> AbstractContextManager[None]:
    """Read one person's own rows, then return to the previous scope. Used by sign-in
    and invitation steps after the person has proved who they are."""
    return _acting_with(session, "app.user_id", user_id)


def acting_in_gym(session: Session, gym_id: UUID) -> AbstractContextManager[None]:
    """Act in one gym for a few statements, then return to the previous scope: a new
    gym's first rows during registration (platform scope accepts no gym rows), and a
    person joining or leaving with their own account. Flush changes before it ends."""
    return _acting_with(session, "app.gym_id", gym_id)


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
