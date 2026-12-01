"""Fake Gemini for the complaint desk's three calls (spec 007). Unit tests never call real APIs.

Every request is recorded as the text Gemini would have received, so tests can prove that no
identity value ever reaches the model (SC-009).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from app.complaints.gemini import (
    CaseSummary,
    ComplaintDraft,
    ComplaintExtraction,
    DraftInput,
    ExtractedValue,
    ExtractInput,
    SummaryInput,
    draft_user_turn,
    extract_user_turn,
    summary_user_turn,
)


class FakeComplaints:
    """Implements Extractor, Drafter and Summariser. Configure per test."""

    def __init__(
        self,
        *,
        extract: Callable[[ExtractInput], list[ExtractedValue]] | None = None,
        statement_en: str = "I received a scam message on {received_at}. {what_happened}",
        suggested_department: str | None = None,
        summary: str = "Bank phishing; money lost.",
        delay: float = 0,
        fail: set[str] | None = None,
    ) -> None:
        self._extract = extract or (lambda inp: [])
        self.statement_en = statement_en
        self.suggested_department = suggested_department
        self.summary = summary
        self.delay = delay
        self.fail = fail or set()
        self.requests: list[str] = []  # every user turn, as Gemini would see it
        self.calls: dict[str, int] = {"extract": 0, "draft": 0, "summary": 0}

    async def _maybe(self, name: str) -> None:
        self.calls[name] += 1
        await asyncio.sleep(self.delay)
        if name in self.fail:
            raise RuntimeError(f"{name} failed")

    async def extract(self, inp: ExtractInput) -> ComplaintExtraction:
        self.requests.append(extract_user_turn(inp))
        await self._maybe("extract")
        return ComplaintExtraction(values=self._extract(inp))

    async def draft(self, inp: DraftInput) -> ComplaintDraft:
        self.requests.append(draft_user_turn(inp))
        await self._maybe("draft")
        return ComplaintDraft(
            statement_en=self.statement_en, suggested_department=self.suggested_department
        )

    async def summarise(self, inp: SummaryInput) -> CaseSummary:
        self.requests.append(summary_user_turn(inp))
        await self._maybe("summary")
        return CaseSummary(summary=self.summary)


def values(*triples: tuple[str, str, str]) -> Callable[[ExtractInput], list[ExtractedValue]]:
    """An extractor that always proposes these (field, value, quote) triples."""
    return lambda inp: [ExtractedValue(field=f, value=v, quote=q) for f, v, q in triples]
