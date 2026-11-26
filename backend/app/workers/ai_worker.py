"""AI agent worker: session state, intent router, analysis pipeline, templated replies.

Run:  uv run arq app.workers.ai_worker.WorkerSettings

STUB: the job is registered but does not process messages yet. The Dec 1 milestone
builds it: load/create the session -> command or intent router -> check_text ->
build_reply -> send through the channel the message came in on -> save
message/analysis/session.
"""

from __future__ import annotations

import logging
from typing import Any, ClassVar

from app.workers.queue import redis_settings

log = logging.getLogger(__name__)


async def process_update(ctx: dict[str, Any], channel: str, update: dict[str, Any]) -> None:
    log.info("received %s update (processing not built yet)", channel)


class WorkerSettings:
    functions: ClassVar = [process_update]
    redis_settings = redis_settings()
