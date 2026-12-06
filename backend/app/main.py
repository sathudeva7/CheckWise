"""FastAPI app.  Run:  uv run uvicorn app.main:app --reload"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import analyse, complaints, desk, family, health, mobile, webhooks
from app.complaints.data import load_all
from app.complaints.identity import expire_closed
from app.config import get_settings
from app.db import get_sessionmaker
from app.pipeline.playbooks import load_playbooks
from app.storage.complaints import cleanup_unfinished

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

CLEANUP_EVERY_S = 24 * 3600


async def _cleanup_once() -> None:
    try:
        async with get_sessionmaker()() as session:
            removed = await cleanup_unfinished(session)
            expired = await expire_closed(session)
            await session.commit()
        if removed:
            log.info("deleted %d unfinished complaints older than 7 days", removed)
        if expired:
            log.info("deleted complainant details of %d tickets closed over 180 days ago", expired)
    except Exception:
        log.exception("complaint cleanup failed; will try again later")


async def _cleanup_daily() -> None:
    """Spec 007: unfinished complaints go after 7 days (FR-020); identity 180 days after closing."""
    while True:
        await _cleanup_once()
        await asyncio.sleep(CLEANUP_EVERY_S)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    get_settings().check_safe_to_start()
    load_all()  # a bad complaint data file stops the API here
    load_playbooks()  # and so does a bad playbooks.json
    task = asyncio.create_task(_cleanup_daily())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Suraksha-Pay API", version="0.1.0", lifespan=lifespan)
app.include_router(health.router)
app.include_router(analyse.router)
app.include_router(webhooks.router)
app.include_router(mobile.router)
app.include_router(complaints.router)
app.include_router(family.router)
app.include_router(desk.router)
