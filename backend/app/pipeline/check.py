"""Runs the pipeline end to end for one message.

redact -> extract + rules -> enrich -> analyse (Gemini) -> guard

The reply (step 6) is built separately in respond.py: the app API returns it block by
block, `/analyse` and the eval as one text.

Any Gemini failure (timeout, error, invalid output, not built yet) falls back to a
rules-only verdict. That fallback is labelled in the reply; it is never silent.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from app.pipeline.analyse import Analyser, AnalysisInput
from app.pipeline.enrich import enrich
from app.pipeline.extract import extract
from app.pipeline.guard import apply_guard
from app.pipeline.redact import redact
from app.pipeline.rules import run_rules
from app.schemas import GeminiAnalysis, ReplyLanguage, Verdict

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CheckResult:
    verdict: Verdict
    redacted_text: str
    latency_ms: int
    model_version: str | None = None  # Gemini model used; None for rules-only checks
    prompt_version: str | None = None  # hash of the system prompt; None for rules-only checks


async def check_text(
    text: str,
    *,
    analyser: Analyser | None,
    timeout_s: float,
    prior_user_acted: bool = False,
    reply_language: ReplyLanguage | None = None,
    device_flagged: bool = False,
) -> CheckResult:
    """`reply_language` is the app user's chosen language (spec 002 research R3): the reply and
    Gemini's warning signs use it. None keeps spec 001's rule (the message's language).
    `device_flagged` is True when the phone's scam classifier flagged the message (spec 006);
    the guard then raises a Low verdict to Medium and uncertain, never lowers."""
    started = time.perf_counter()
    redacted = redact(text)
    facts = extract(redacted.text)
    hits = run_rules(redacted.text)
    enrichment = await enrich(facts)

    model: GeminiAnalysis | None = None
    if analyser is not None:
        inp = AnalysisInput(
            text=redacted.text,
            media=None,
            mime_type=None,
            facts=facts,
            rule_hits=hits,
            enrichment=enrichment,
            flag_language=reply_language,
        )
        try:
            model = await asyncio.wait_for(analyser.analyse(inp), timeout=timeout_s)
        except Exception:
            log.exception("gemini analysis failed; falling back to rules-only")
            model = None

    verdict = apply_guard(
        model,
        source_text=redacted.text,
        facts=facts,
        rule_hits=hits,
        enrichment=enrichment,
        prior_user_acted=prior_user_acted,
        device_flagged=device_flagged,
    )
    if reply_language is not None:
        verdict = verdict.model_copy(update={"reply_language": reply_language})
    latency_ms = int((time.perf_counter() - started) * 1000)
    return CheckResult(
        verdict=verdict,
        redacted_text=redacted.text,
        latency_ms=latency_ms,
        model_version=getattr(analyser, "model_name", None) if model else None,
        prompt_version=getattr(analyser, "prompt_version", None) if model else None,
    )


# TODO(media): check_media(image/audio bytes) — Gemini returns the transcript, then
# extract + rules run on the transcript and guard uses it as ground truth
# (source_text=None). Rules-only fallback for media: ask the user to paste the text.
