"""Rule 1 at the database layer (B4): without a scope nothing is visible, and one gym's
scope never shows another gym's rows, even if application code forgot a filter."""

from sqlalchemy import text

from app.core.db import scoped_session
from tests.factories import make_gym

GYM_TABLES = ("gyms", "gym_roles", "invitations", "audit_entries")


def test_no_scope_means_no_rows() -> None:
    make_gym()
    with scoped_session() as session:
        for table in (*GYM_TABLES, "users", "sessions"):
            assert session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == 0, table


def test_one_gym_never_sees_another_gyms_rows() -> None:
    a, b = make_gym("gym-a", "Gym A"), make_gym("gym-b", "Gym B")
    with scoped_session(gym_id=a.gym_id) as session:
        for table, column in (
            ("gyms", "id"),
            ("gym_roles", "gym_id"),
            ("invitations", "gym_id"),
            ("audit_entries", "gym_id"),
        ):
            other = session.execute(
                text(f"SELECT count(*) FROM {table} WHERE {column} = :b"), {"b": b.gym_id}
            ).scalar_one()
            assert other == 0, table


def test_app_role_cannot_write_another_gyms_rows() -> None:
    import pytest
    from sqlalchemy.exc import ProgrammingError

    a, b = make_gym("gym-a", "Gym A"), make_gym("gym-b", "Gym B")
    with pytest.raises(ProgrammingError), scoped_session(gym_id=a.gym_id) as session:
        session.execute(
            text(
                "INSERT INTO invitations (id, gym_id, mobile, name, role, token_hash, expires_at)"
                " VALUES (gen_random_uuid(), :b, '+919999999999', 'x', 'member', 'h', now())"
            ),
            {"b": b.gym_id},
        )


def test_audit_entries_cannot_be_changed() -> None:
    import pytest
    from sqlalchemy.exc import DBAPIError

    a = make_gym()
    with pytest.raises(DBAPIError), scoped_session(gym_id=a.gym_id) as session:
        session.execute(text("UPDATE audit_entries SET action = 'edited'"))
