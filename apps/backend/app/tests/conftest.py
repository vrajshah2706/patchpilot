"""
Setup file for test database, session management
"""

import os
from collections.abc import Iterator
from pathlib import Path

# Changing database name
# Real environment variable will take priority over the .env file
os.environ["POSTGRES_DB"] = "patchpilot_test"

import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command
from app.config import get_settings

get_settings.cache_clear()

# apps/backend
BACKEND_DIR = Path(__file__).resolve().parents[2]


def _ensure_database_exists(url: str) -> None:
    parsed = make_url(url)

    # Safety - Ensures destructice test setup never runs against a non-test database.
    assert parsed.database is not None and parsed.database.endswith("_test")

    # Creating engine
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")

    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": parsed.database}
        ).scalar()

        if not exists:
            # Create database
            conn.execute(text(f'CREATE DATABASE "{parsed.database}"'))

    admin.dispose()


@pytest.fixture(scope="session")
def migrated_engine() -> Iterator[Engine]:
    # Getting database url
    url = get_settings().database_url
    _ensure_database_exists(url)

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")  # env.py reads the URL from settings

    # Setup and tear down of engine
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(migrated_engine: Engine) -> Iterator[Session]:
    connection = migrated_engine.connect()
    outer = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()
