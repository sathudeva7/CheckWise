"""Redis queue (arq). The webhook only verifies and enqueues, so it answers fast;
the AI agent worker does the slow work."""

from __future__ import annotations

from typing import Any, Protocol

from arq.connections import RedisSettings

from app.config import get_settings

PROCESS_UPDATE = "process_update"  # AI agent worker job name
FILE_REFERRAL = "file_referral"  # filing agent worker job name


class Queue(Protocol):
    async def enqueue_job(self, function: str, *args: Any, **kwargs: Any) -> Any: ...


def redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)
