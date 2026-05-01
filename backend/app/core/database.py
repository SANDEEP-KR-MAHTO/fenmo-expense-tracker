"""SQLAlchemy engine, session factory, and dependency.

Using SQLAlchemy 2.0 style. SQLite is fine for local development and tests;
production should set DATABASE_URL to a Postgres connection string.
"""
from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import settings

# SQLite needs check_same_thread=False to work with FastAPI's threadpool;
# Postgres ignores this kwarg.
_connect_args = (
    {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=_connect_args,
    pool_pre_ping=True,  # auto-recover dropped connections (important for free-tier Postgres)
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    future=True,
    expire_on_commit=False,
)

Base = declarative_base()


def init_db() -> None:
    """Create tables. Safe to call repeatedly; uses CREATE TABLE IF NOT EXISTS."""
    # Importing models here ensures they are registered on Base.metadata
    from app.models import expense  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
