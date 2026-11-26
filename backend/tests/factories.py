"""Small builders for test data."""

from __future__ import annotations

from typing import Any

from app.schemas import GeminiAnalysis


def gemini(**overrides: Any) -> GeminiAnalysis:
    base: dict[str, Any] = {
        "transcript": "",
        "language": "en",
        "is_received_message": True,
        "indicators": [],
        "requested_action": "none",
        "scam_type": "OK",
        "red_flags": [],
        "risk": "Low",
        "user_acted": False,
        "summary_en": "test",
    }
    base.update(overrides)
    return GeminiAnalysis.model_validate(base)
