from __future__ import annotations

from typing import cast

from arq import create_pool
from fastapi import Request
from redis.asyncio import Redis

from app.config import Settings, get_settings
from app.data import Contact, load_directory
from app.pipeline.analyse import Analyser, GeminiAnalyser
from app.workers.queue import Queue, redis_settings


def get_analyser() -> Analyser | None:
    settings = get_settings()
    if settings.gemini_api_key and settings.gemini_flash_model:
        return GeminiAnalyser(settings)
    return None


def get_directory() -> tuple[Contact, ...]:
    return load_directory(require_verified=get_settings().is_production)


async def get_queue(request: Request) -> Queue:
    queue = getattr(request.app.state, "queue", None)
    if queue is None:
        queue = await create_pool(redis_settings())
        request.app.state.queue = queue
    return queue


async def get_redis(request: Request) -> Redis:
    """Redis for the app's rate limits; reuses the arq pool (an ArqRedis is a Redis client)."""
    return cast(Redis, await get_queue(request))


def settings_dep() -> Settings:
    return get_settings()
