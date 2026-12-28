"""Tests run against a real PostgreSQL database (B13), `gymee_test`, started by `make up`.

Each session migrates down to nothing and back up, which proves every migration works
in both directions. Each test starts from empty tables.
"""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://gymee_app:gymee_app@localhost:5433/gymee_test")
os.environ.setdefault(
    "DATABASE_MIGRATION_URL",
    "postgresql+psycopg://gymee_owner:gymee_owner@localhost:5433/gymee_test",
)
os.environ.setdefault("DEV_INBOX_PATH", "/tmp/test-inbox.jsonl")
os.environ.setdefault("DEV_GATEWAY_PATH", "/tmp/test-gateway.jsonl")
os.environ.setdefault("STORAGE_LOCAL_DIR", "/tmp/test-storage")
os.environ.setdefault("GOOGLE_SIGN_IN_PROVIDER", "fake")
os.environ.setdefault("PUSH_PROVIDER", "fake")

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app import worker
from app.core.clock import clock
from app.core.settings import get_settings

worker.load_handlers()

OWNER_URL = os.environ["DATABASE_MIGRATION_URL"]


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    config = Config("alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    yield


@pytest.fixture(autouse=True)
def empty_tables(migrated_database: None) -> Iterator[None]:
    engine = create_engine(OWNER_URL)
    with engine.begin() as conn:
        tables = (
            conn.execute(
                text("select tablename from pg_tables where schemaname='public' and tablename <> 'alembic_version'")
            )
            .scalars()
            .all()
        )
        if tables:
            conn.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
    engine.dispose()
    Path(get_settings().DEV_INBOX_PATH).unlink(missing_ok=True)
    Path(get_settings().DEV_GATEWAY_PATH).unlink(missing_ok=True)
    yield
    clock.unfreeze()
