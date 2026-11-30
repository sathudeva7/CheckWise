"""Shared fixtures."""

import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import get_settings

# Tests for the offline classifier tools import `eval.classifier` from the repo root (spec 006).
_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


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
