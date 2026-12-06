"""Test doubles shared across test modules. Unit tests never call real APIs."""

from __future__ import annotations

import asyncio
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


class FakeMailer:
    """Stands in for SmtpMailer: keeps what would be sent, or fails."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, Any]] = []  # (to, Mail)

    async def send(self, *, to: str, mail: Any) -> None:
        if self.fail:
            raise RuntimeError(f"could not deliver to {to}")
        self.sent.append((to, mail))
