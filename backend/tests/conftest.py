"""Shared fixtures."""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import get_settings


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    """A database session inside a transaction that is rolled back after the test.

    Needs PostgreSQL with migrations applied (CI provides it; locally: docker compose up -d and
    uv run alembic upgrade head). Skipped with a clear reason when the database is unreachable.
    """
    engine = create_async_engine(get_settings().database_url)
    try:
        conn = await engine.connect()
    except Exception as e:  # pragma: no cover - depends on the environment
        await engine.dispose()
        pytest.skip(f"PostgreSQL not reachable ({type(e).__name__}); start it with docker compose")
    trans = await conn.begin()
    s = AsyncSession(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
    try:
        yield s
    finally:
        await s.close()
        await trans.rollback()
        await conn.close()
        await engine.dispose()
