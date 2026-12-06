"""Test doubles shared across test modules. Unit tests never call real APIs."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from app.pipeline.analyse import AnalysisInput
from app.schemas import GeminiAnalysis


class FakeAnalyser:
    """Stands in for GeminiAnalyser: returns a fixed result, sleeps, or fails."""

    def __init__(
        self, result: GeminiAnalysis | None = None, delay: float = 0, fail: bool = False
    ) -> None:
        self.result, self.delay, self.fail = result, delay, fail
        self.seen: AnalysisInput | None = None
        self.calls = 0
        self.cancelled = False

    async def analyse(self, inp: AnalysisInput) -> GeminiAnalysis:
        self.seen = inp
        self.calls += 1
        try:
            await asyncio.sleep(self.delay)
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        if self.fail:
            raise RuntimeError("boom")
        assert self.result is not None
        return self.result


@dataclass
class SentMessage:
    chat_id: int
    text: str
    kwargs: dict[str, Any]


@dataclass
class FakeTelegramBot:
    """Records what the bot would send to Telegram."""

    sent: list[SentMessage] = field(default_factory=list)
    actions: list[tuple[int, str]] = field(default_factory=list)
    fail_send: bool = False

    async def send_message(self, chat_id: int, text: str, **kwargs: Any) -> Any:
        if self.fail_send:
            raise RuntimeError("telegram down")
        self.sent.append(SentMessage(chat_id=chat_id, text=text, kwargs=kwargs))
        return {"message_id": len(self.sent)}

    async def send_chat_action(self, chat_id: int, action: str, **kwargs: Any) -> bool:
        self.actions.append((chat_id, action))
        return True


class FakeQueue:
    """Records enqueued jobs instead of talking to Redis."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    async def enqueue_job(self, function: str, *args: Any, **kwargs: Any) -> None:
        self.jobs.append((function, args, kwargs))


class FakeMailer:
    """Stands in for SmtpMailer: keeps what would be sent, or fails."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, Any]] = []  # (to, Mail)

    async def send(self, *, to: str, mail: Any) -> None:
        if self.fail:
            raise RuntimeError(f"could not deliver to {to}")
        self.sent.append((to, mail))
