"""Shared Pytest fixtures using real async SQLAlchemy schema & dependency overrides."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.deps import (
    get_ai_rate_limiter,
    get_api_exec_rate_limiter,
    get_auth_rate_limiter,
)
from app.core.database import get_db_session
from app.main import app
from app.models import Base


@event.listens_for(Engine, "connect")
def _enable_sqlite_fks(dbapi_connection: object, _connection_record: object) -> None:
    """Ensure SQLite enforces foreign key constraints just like PostgreSQL."""
    cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Yield an isolated async DB session with the complete TestFlow ORM schema."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    """Provide an HTTPX test client wired to the isolated test DB session."""

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _reset_rate_limiters() -> None:
    """Keep tests isolated without weakening production rate-limit thresholds."""
    get_auth_rate_limiter().reset()
    get_api_exec_rate_limiter().reset()
    get_ai_rate_limiter().reset()
