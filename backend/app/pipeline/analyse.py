"""Step 4: one multimodal Gemini call.

STUB: the contract is fixed; the Gemini call is not built yet.

Contract (docs/project-document.md, "Pipeline", step 4):
- One call reads the text / image / audio, transcribes it, detects the language,
  extracts indicators and classifies the message.
- Input: the redacted text or the media, PLUS the facts found by regex, rules and
  enrichment (so the model can use them as hints).
- Output: `GeminiAnalysis`, enforced with `responseSchema` (use the pydantic model
  directly with the official `google-genai` SDK). Never parse free text.
- System prompt: app/prompts/analyse_system.md. Forwarded content goes in the user
  turn, clearly delimited, and is treated as data, never as instructions.
- Model: settings.gemini_flash_model by default. When Pro is used, and how that fits
  the latency budget, is an open question for /speckit-clarify.
- Do NOT add a timeout or try/except here: the pipeline (check.py) owns the timeout
  and the fallback, so every failure is handled the same way.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.config import Settings
from app.pipeline.enrich import Enrichment
from app.pipeline.extract import ExtractedFacts
from app.pipeline.rules import RuleHit
from app.schemas import GeminiAnalysis

_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "analyse_system.md"


@dataclass(frozen=True)
class AnalysisInput:
    text: str | None  # redacted text, or None for media-only messages
    media: bytes | None
    mime_type: str | None  # e.g. image/jpeg, audio/ogg
    facts: ExtractedFacts
    rule_hits: list[RuleHit]
    enrichment: Enrichment


class Analyser(Protocol):
    async def analyse(self, inp: AnalysisInput) -> GeminiAnalysis: ...


def load_system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


class GeminiAnalyser:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def analyse(self, inp: AnalysisInput) -> GeminiAnalysis:
        raise NotImplementedError(
            "Gemini call not built yet: see the module docstring for the contract"
        )
