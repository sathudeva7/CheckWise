"""AI agent worker: one Telegram update in, at most one reply out (contracts/telegram-bot.md).

Run:  uv run arq app.workers.ai_worker.WorkerSettings

Rows, checked in order:
1. update already answered          -> nothing
2. not a private chat               -> group_redirect once per chat, then nothing
3. over the per-minute limit        -> slow_down once per minute, then nothing
4. /start, /help, greeting, thanks  -> welcome
5. no text (photo, voice, ...)      -> text_only
6. text                             -> typing, check, verdict reply, store

The "replied" marker is set right after a reply is sent, so an arq retry never sends twice.
Nothing raises after the reply is sent; a failure before it raises so arq retries.
Follow-up messages (sessions, intent router) arrive in the Dec 4 milestone.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any, ClassVar

from app.channels.telegram import InboundMessage, parse_update, send_reply, send_typing
from app.config import Settings, get_settings
from app.conversation.commands import is_greeting
from app.data import load_directory
from app.pipeline.analyse import Analyser, GeminiAnalyser
from app.pipeline.check import CheckResult, check_text
from app.pipeline.respond import build_notice, build_reply
from app.storage.checks import save_check, user_hash
from app.workers.queue import redis_settings

log = logging.getLogger(__name__)

RATE_LIMIT_PER_MINUTE = 10
REPLIED_TTL_S = 3600
GROUP_NOTICE_TTL_S = 30 * 86_400

SaveFn = Callable[[int, CheckResult, int], Awaitable[None]]


def _current_minute() -> int:
    return int(time.time() // 60)


async def _send(ctx: dict[str, Any], msg: InboundMessage, text: str) -> None:
    await send_reply(ctx["bot"], msg, text)
    await ctx["redis"].set(f"tg:replied:{msg.update_id}", 1, ex=REPLIED_TTL_S)


async def _over_rate_limit(ctx: dict[str, Any], msg: InboundMessage, uid: str) -> bool:
    key = f"rl:{uid}:{_current_minute()}"
    count = await ctx["redis"].incr(key)
    if count == 1:
        await ctx["redis"].expire(key, 60)
    if count <= RATE_LIMIT_PER_MINUTE:
        return False
    if count == RATE_LIMIT_PER_MINUTE + 1:
        await _send(ctx, msg, build_notice("slow_down", "en"))
    return True


async def process_update(ctx: dict[str, Any], channel: str, update: dict[str, Any]) -> None:
    started = time.perf_counter()
    settings: Settings = ctx["settings"]
    msg = parse_update(update)
    if msg is None:
        return
    redis = ctx["redis"]

    # 1. Already answered (redelivery or retry after a successful send).
    if await redis.exists(f"tg:replied:{msg.update_id}"):
        return

    # 2. Groups: one redirect per chat.
    if msg.chat_type != "private":
        if await redis.set(f"tg:group:{msg.chat_id}", 1, nx=True, ex=GROUP_NOTICE_TTL_S):
            await _send(ctx, msg, build_notice("group_redirect", "en"))
        return

    # 3. Rate limit, keyed by the pseudonymous id (raises if USER_ID_SECRET is missing).
    uid = user_hash(msg.chat_id, settings.user_id_secret)
    if await _over_rate_limit(ctx, msg, uid):
        return

    # 4. Welcome.
    if msg.text is not None and is_greeting(msg.text):
        await _send(ctx, msg, build_notice("welcome", "en"))
        return

    # 5. Not text.
    if msg.text is None:
        await _send(ctx, msg, build_notice("text_only", "en"))
        return

    # 6. Check the message.
    await send_typing(ctx["bot"], msg)
    analyser: Analyser | None = ctx["analyser"]
    result = await check_text(msg.text, analyser=analyser, timeout_s=settings.gemini_timeout_s)
    await _send(ctx, msg, build_reply(result.verdict, directory=ctx["directory"]))

    latency_ms = int((time.perf_counter() - started) * 1000)
    try:
        save: SaveFn = ctx["save"]
        await save(msg.chat_id, result, latency_ms)
    except Exception:
        log.exception("could not store check for update %s (reply was sent)", msg.update_id)


async def on_startup(ctx: dict[str, Any]) -> None:
    from telegram import Bot

    from app.db import get_sessionmaker

    settings = get_settings()
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")
    if not settings.user_id_secret:
        raise RuntimeError("USER_ID_SECRET is not set")

    bot = Bot(settings.telegram_bot_token)
    await bot.initialize()
    sessionmaker = get_sessionmaker()

    async def save(chat_id: int, result: CheckResult, latency_ms: int) -> None:
        async with sessionmaker() as session:
            await save_check(
                session,
                chat_id=chat_id,
                result=result,
                latency_ms=latency_ms,
                secret=settings.user_id_secret,
            )
            await session.commit()

    analyser: Analyser | None = None
    if settings.gemini_api_key and settings.gemini_flash_model:
        analyser = GeminiAnalyser(settings)
    else:
        log.warning("Gemini not configured: every reply will be a labelled basic check")

    ctx.update(
        settings=settings,
        bot=bot,
        analyser=analyser,
        directory=load_directory(require_verified=settings.is_production),
        save=save,
    )  # ctx["redis"] is provided by arq


async def on_shutdown(ctx: dict[str, Any]) -> None:
    from app.db import get_engine

    bot = ctx.get("bot")
    if bot is not None:
        await bot.shutdown()
    await get_engine().dispose()


class WorkerSettings:
    functions: ClassVar = [process_update]
    on_startup = on_startup
    on_shutdown = on_shutdown
    redis_settings = redis_settings()
    max_tries = 3
