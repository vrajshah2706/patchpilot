"""
Database connection and session management for the FastAPI application.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

settings = get_settings()

# Engine creation for SQLAlchemy using the database URL from settings
# pool_pre_ping=True tests a connection before using it, so a restarted database
# doesn't cause "connection closed" errors on the first request afterwards.
# echo , For logs in terminal
engine = create_engine(settings.database_url, echo=settings.debug, pool_pre_ping=True)

# Factory that produces a new Session per call.
# expire_on_commit=False: objects stay readable after commit() instead of
# triggering a hidden re-query (and errors once the session is closed).
# autoflush=False: changes are sent to the DB only on flush()/commit(),
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
