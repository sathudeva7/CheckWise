"""Long-polling runner for development and the recorded demo (research R4).

    uv run python -m app.channels.telegram_poll

Receives Telegram messages without a public URL and enqueues each one for the AI agent worker
(same job id rule as the webhook, so a message is answered once). Run the worker alongside:
    uv run arq app.workers.ai_worker.WorkerSettings
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Protocol

from app.config import get_settings
from app.workers.queue import PROCESS_UPDATE, Queue, job_id_for, redis_settings

log = logging.getLogger(__name__)

POLL_TIMEOUT_S = 30


class UpdateLike(Protocol):
    update_id: int

    def to_dict(self) -> dict[str, Any]: ...


class PollingBot(Protocol):
    async def get_updates(
        self,
        *,
        offset: int | None,
        timeout: Any,  # noqa: ASYNC109 - name fixed by the Telegram Bot API
        allowed_updates: Any,
    ) -> Any: ...


async def poll_once(bot: PollingBot, queue: Queue, offset: int | None) -> int | None:
    """Fetch one batch of updates, enqueue them, and return the next offset."""
    updates: list[UpdateLike] = list(
        await bot.get_updates(offset=offset, timeout=POLL_TIMEOUT_S, allowed_updates=["message"])
    )
    for update in updates:
        await queue.enqueue_job(
            PROCESS_UPDATE, "tg", update.to_dict(), _job_id=job_id_for("tg", update.update_id)
        )
    if updates:
        return max(u.update_id for u in updates) + 1
    return offset


async def main() -> None:
    from arq import create_pool
    from telegram import Bot

    settings = get_settings()
    if not settings.telegram_bot_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set in .env")
    queue = await create_pool(redis_settings())
    async with Bot(settings.telegram_bot_token) as bot:
        await bot.delete_webhook(drop_pending_updates=False)
        me = await bot.get_me()
        log.info("polling as @%s — press Ctrl-C to stop", me.username)
        offset: int | None = None
        while True:
            try:
                offset = await poll_once(bot, queue, offset)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("polling failed; retrying in 3 s")
                await asyncio.sleep(3)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("stopped")
