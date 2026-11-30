"""Counters for the app API's rate limits (spec 002).

Redis holds them by default. `RATE_LIMIT_STORE=memory` keeps them in the API process instead, so
a demo deployment needs no Redis server. That is for ONE server process only: the counts are lost
when the process restarts and are not shared between instances, so the limits are weaker than
with Redis. The Telegram worker's queue still needs Redis.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol


class Counters(Protocol):
    """The two Redis commands the limits use."""

    async def incr(self, name: str) -> int: ...

    async def expire(self, name: str, time: int) -> object: ...


class MemoryCounters:
    """`incr` and `expire` like Redis, in this process. Finished windows are forgotten."""

    DEFAULT_TTL_S = 2 * 60 * 60  # for a key that was counted but never given a window
    _SWEEP_EVERY_S = 1.0

    def __init__(self, now: Callable[[], float] = time.monotonic) -> None:
        self._now = now
        self._counts: dict[str, tuple[int, float]] = {}  # key -> (count, ends at)
        self._swept_at = now()

    def __len__(self) -> int:
        return len(self._counts)

    def _sweep(self, now: float) -> None:
        if now - self._swept_at < self._SWEEP_EVERY_S:
            return
        self._swept_at = now
        self._counts = {k: v for k, v in self._counts.items() if v[1] > now}

    async def incr(self, name: str) -> int:
        now = self._now()
        self._sweep(now)
        count, ends_at = self._counts.get(name, (0, 0.0))
        if ends_at <= now:
            count, ends_at = 0, now + self.DEFAULT_TTL_S
        self._counts[name] = (count + 1, ends_at)
        return count + 1

    async def expire(self, name: str, time: int) -> bool:
        entry = self._counts.get(name)
        if entry is None:
            return False
        self._counts[name] = (entry[0], self._now() + time)
        return True


async def over_limit(counters: Counters, key: str, limit: int, window_s: int) -> bool:
    """Counts one more for `key`; true when that is more than `limit` in the current window."""
    count = await counters.incr(key)
    if count == 1:
        await counters.expire(key, window_s)
    return count > limit
