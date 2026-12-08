"""How the message check and the complaint helper talk to Gemini.

Google's answers are often "busy" (503) or very slow, which would show the user "AI
unavailable" after a single request. So:

- a busy answer is sent again, to the same model, a few times (`make_client`);
- a request with no answer after a few seconds gets a second copy, and whichever answers first
  is used (`generate`). This costs an extra request only when Google is slow.

The caller's time limit (settings.gemini_timeout_s) still covers everything together, so nobody
waits longer than before, and the labelled fallback still runs when nothing answers. A bad
request or a used-up quota (4xx) is not sent again.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from google import genai
from google.genai import types

from app.config import Settings

RETRY = types.HttpRetryOptions(
    attempts=4,  # the first call and three more
    initial_delay=0.5,  # seconds
    max_delay=2.0,
    jitter=0.3,
    http_status_codes=[500, 502, 503, 504],
)
BACKUP_AFTER_S = 3.0


def make_client(
    settings: Settings, *, http_client: httpx.AsyncClient | None = None
) -> genai.Client:
    """`http_client` is for tests: they answer in Google's place."""
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(retry_options=RETRY, httpx_async_client=http_client),
    )


async def generate(client: Any, **request: Any) -> Any:
    """`generate_content`, with a second copy of the request when the first one is slow."""

    def send() -> asyncio.Task[Any]:
        return asyncio.ensure_future(client.aio.models.generate_content(**request))

    first = send()
    running = {first}
    try:
        await asyncio.wait(running, timeout=BACKUP_AFTER_S)
        if not first.done():
            running.add(send())
        while True:
            done, running = await asyncio.wait(running, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                if task.exception() is None:
                    return task.result()
            if not running:
                return done.pop().result()  # nothing worked: raises that request's error
    finally:
        for task in running:
            task.cancel()
