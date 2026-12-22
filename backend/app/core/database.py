"""Async SQLAlchemy 2 engine, session dependency, and DB health probe."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Lazily create the shared async SQLAlchemy engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            pool_pre_ping=True,
            future=True,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Lazily create the async session maker."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _session_factory


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with get_session_factory()() as session:
        yield session


async def check_database_connectivity() -> tuple[bool, str]:
    """Execute a lightweight SELECT 1 query and report the actual DB dialect honestly."""
    engine = get_engine()
    dialect = "SQLite" if engine.url.drivername.startswith("sqlite") else "PostgreSQL"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True, f"{dialect} connection verified."
    except Exception as exc:  # noqa: BLE001
        return False, f"{dialect} unavailable ({type(exc).__name__})."


async def dispose_engine() -> None:
    """Cleanly close pooled DB connections on application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
