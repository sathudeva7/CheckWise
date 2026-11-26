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


def job_id_for(channel: str, update_id: int) -> str:
    """One job per incoming update. arq refuses a second job with the same id while the first is
    queued, running, or its result is kept (1 h), so redelivered updates are dropped (research R5).
    """
    return f"{channel}-{update_id}"


def redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)
