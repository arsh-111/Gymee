"""Migrations run as the table owner role, never as the app role (B4)."""

import os

from alembic import context
from sqlalchemy import create_engine

from app.core.settings import get_settings

url = os.environ.get("MIGRATION_URL_OVERRIDE") or get_settings().DATABASE_MIGRATION_URL
engine = create_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection, transaction_per_migration=True)
    with context.begin_transaction():
        context.run_migrations()
