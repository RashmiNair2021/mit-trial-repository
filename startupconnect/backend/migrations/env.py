"""Alembic environment: uses the application's models and SC_DATABASE_URL."""
from __future__ import annotations

from alembic import context
from sqlalchemy import text

import app.models  # noqa: F401  (registers all tables on Base.metadata)
from app.core.config import get_settings
from app.core.database import Base, get_engine

target_metadata = Base.metadata


def run_offline() -> None:
    context.configure(url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"}, compare_type=True)
    with context.begin_transaction():
        if context.get_context().dialect.name == "postgresql":
            context.execute("CREATE EXTENSION IF NOT EXISTS vector")  # needs a role allowed to create extensions
        context.run_migrations()


def run_online() -> None:
    engine = get_engine()
    with engine.connect() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
        context.configure(connection=conn, target_metadata=target_metadata, compare_type=True,
                          render_as_batch=conn.dialect.name == "sqlite")
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
