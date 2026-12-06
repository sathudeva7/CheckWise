"""Redis connection (arq): the filing worker's queue, and the app API's rate-limit counters."""

from __future__ import annotations

from typing import Any, Protocol

from arq.connections import RedisSettings

from app.config import get_settings

FILE_REFERRAL = "file_referral"  # filing agent worker job name


class Queue(Protocol):
    async def enqueue_job(self, function: str, *args: Any, **kwargs: Any) -> Any: ...


def redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)
