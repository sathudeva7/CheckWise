"""The app API's rate-limit counters without Redis (RATE_LIMIT_STORE=memory).

For a single-server demo deployment only: the counters live in the API process. No network, no
database, no Redis.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import Request

from app.api import deps
from app.api.rate_limit import MemoryCounters, over_limit
from app.config import Settings


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _request() -> Request:
    return cast(Request, SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace())))


async def test_counts_up_to_the_limit_then_refuses() -> None:
    counters = MemoryCounters(now=Clock())
    results = [await over_limit(counters, "rl:app:dev:1:5", limit=3, window_s=60) for _ in range(5)]
    assert results == [False, False, False, True, True]


async def test_keys_are_counted_apart() -> None:
    counters = MemoryCounters(now=Clock())
    for _ in range(3):
        assert not await over_limit(counters, "rl:app:dev:1:5", limit=3, window_s=60)
    assert not await over_limit(counters, "rl:app:dev:2:5", limit=3, window_s=60)
    assert await over_limit(counters, "rl:app:dev:1:5", limit=3, window_s=60)


async def test_a_window_ends_and_the_count_starts_again() -> None:
    clock = Clock()
    counters = MemoryCounters(now=clock)
    for _ in range(4):
        await over_limit(counters, "k", limit=3, window_s=60)
    assert await over_limit(counters, "k", limit=3, window_s=60)
    clock.t += 60
    assert not await over_limit(counters, "k", limit=3, window_s=60)


async def test_the_window_starts_at_the_first_count_and_is_not_pushed_back() -> None:
    clock = Clock()
    counters = MemoryCounters(now=clock)
    await over_limit(counters, "k", limit=1, window_s=60)
    clock.t += 59
    assert await over_limit(counters, "k", limit=1, window_s=60)
    clock.t += 1  # 60 s after the first count, although the second count was 1 s ago
    assert not await over_limit(counters, "k", limit=1, window_s=60)


async def test_finished_windows_are_forgotten() -> None:
    clock = Clock()
    counters = MemoryCounters(now=clock)
    for i in range(500):
        await over_limit(counters, f"rl:app:dev:{i}:1", limit=10, window_s=60)
    assert len(counters) == 500
    clock.t += 61
    await over_limit(counters, "rl:app:dev:new:2", limit=10, window_s=60)
    assert len(counters) == 1


async def test_a_count_without_a_window_still_ends() -> None:
    """A key that was counted but never given a window must not live for ever."""
    clock = Clock()
    counters = MemoryCounters(now=clock)
    assert await counters.incr("k") == 1
    clock.t += MemoryCounters.DEFAULT_TTL_S + 1
    assert await counters.incr("k") == 1


async def test_memory_store_is_used_when_configured_and_redis_is_never_opened(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def no_redis(*_: Any, **__: Any) -> None:
        raise AssertionError("Redis must not be opened when RATE_LIMIT_STORE=memory")

    monkeypatch.setattr(deps, "create_pool", no_redis)
    monkeypatch.setattr(deps, "get_settings", lambda: Settings(rate_limit_store="memory"))
    request = _request()

    first = await deps.get_redis(request)
    second = await deps.get_redis(request)

    assert isinstance(first, MemoryCounters)
    assert first is second, "one set of counters for the whole API process"


def test_redis_is_the_default_store() -> None:
    assert Settings(_env_file=None).rate_limit_store == "redis"  # pyright: ignore[reportCallIssue]


def test_an_unknown_store_is_refused() -> None:
    with pytest.raises(ValueError):
        Settings(rate_limit_store="disk")  # pyright: ignore[reportArgumentType]
