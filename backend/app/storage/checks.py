"""Store one check: the masked message and the analysis, for an app user.

data-model.md: users / messages / analyses. Never stored: names, phone numbers, or any
unmasked secret (the pipeline only ever hands us redacted text).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Analysis, Message, MessageType
from app.pipeline.check import CheckResult
from app.pipeline.language import script_language


async def save_app_check(
    session: AsyncSession,
    *,
    user_id: int,
    origin: str,
    result: CheckResult,
    latency_ms: int,
) -> int:
    """Store one app check for an existing app user and return the message id (spec 002).

    The sender label and on-device rule hits are never passed here, so they cannot be stored.
    The caller commits.
    """
    return await _insert_message_and_analysis(
        session, user_id=user_id, origin=origin, result=result, latency_ms=latency_ms
    )


async def _insert_message_and_analysis(
    session: AsyncSession,
    *,
    user_id: int,
    origin: str | None,
    result: CheckResult,
    latency_ms: int,
) -> int:
    verdict = result.verdict
    detected = verdict.language.value if verdict.language else script_language(result.redacted_text)
    message = Message(
        user_id=user_id,
        type=MessageType.TEXT,
        raw_ref=None,
        extracted_text=result.redacted_text,
        lang=detected,
        origin=origin,
    )
    session.add(message)
    await session.flush()

    session.add(
        Analysis(
            message_id=message.id,
            scam_type=verdict.scam_type,
            risk=verdict.risk,
            red_flags=[f.model_dump(mode="json") for f in verdict.red_flags],
            user_acted=verdict.user_acted,
            source=verdict.source,
            overrides=verdict.overrides,
            model_version=result.model_version,
            prompt_version=result.prompt_version,
            latency_ms=latency_ms,
            needs_review=verdict.uncertain,
            bank_first=verdict.bank_first,
            indicators=[i.model_dump(mode="json") for i in verdict.indicators],
        )
    )
    await session.flush()
    return message.id
