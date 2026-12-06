from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import cast

from arq import create_pool
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.rate_limit import Counters, MemoryCounters
from app.complaints.gemini import GeminiComplaints
from app.config import Settings, get_settings
from app.data import Contact, load_directory
from app.db import get_sessionmaker
from app.family.alert import Mailer, SmtpMailer
from app.pipeline.analyse import Analyser, GeminiAnalyser
from app.workers.queue import Queue, redis_settings

log = logging.getLogger(__name__)


def get_analyser() -> Analyser | None:
    settings = get_settings()
    if settings.gemini_api_key and settings.gemini_flash_model:
        return GeminiAnalyser(settings)
    return None


def get_complaint_ai() -> GeminiComplaints | None:
    """The complaint helper's Gemini calls (spec 007), or None: the app then uses the basic form."""
    settings = get_settings()
    if settings.gemini_api_key and settings.gemini_flash_model:
        return GeminiComplaints(settings)
    return None


def get_mailer() -> Mailer | None:
    """Sends the family alert emails, or None when email or the identity key is not set up."""
    settings = get_settings()
    return SmtpMailer(settings) if settings.family_alert_available else None


def get_session_opener() -> Callable[[], AbstractAsyncContextManager[AsyncSession]]:
    """Opens a fresh session for work that runs after the response (spec 007 AI summary)."""
    return get_sessionmaker()


def get_directory() -> tuple[Contact, ...]:
    return load_directory(require_verified=get_settings().is_production)


async def get_queue(request: Request) -> Queue:
    queue = getattr(request.app.state, "queue", None)
    if queue is None:
        queue = await create_pool(redis_settings())
        request.app.state.queue = queue
    return queue


async def get_redis(request: Request) -> Counters:
    """Counters for the app's rate limits.

    Redis by default, reusing the arq pool (an ArqRedis is a Redis client). With
    `RATE_LIMIT_STORE=memory` they live in this process and Redis is never opened.
    """
    if get_settings().rate_limit_store == "memory":
        counters = getattr(request.app.state, "memory_counters", None)
        if counters is None:
            log.warning(
                "rate limits are kept in memory (RATE_LIMIT_STORE=memory): they reset when the "
                "API restarts and are not shared between instances; run one instance only"
            )
            counters = MemoryCounters()
            request.app.state.memory_counters = counters
        return counters
    return cast(Counters, await get_queue(request))


def settings_dep() -> Settings:
    return get_settings()
