"""The admin's AI summary of a ticket (spec 007 FR-033; research R10).

Runs as a FastAPI background task after the citizen's submit. It gets the English statement and
the confirmed fields, never the complainant's identity. On any failure the ticket simply has no
summary: the ticket itself was already created.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from sqlalchemy.ext.asyncio import AsyncSession

from app.complaints.fields import FieldValue, display
from app.complaints.gemini import Summariser, SummaryInput
from app.complaints.intake import PREFILL_KEYS
from app.models import Case, CaseEvent, Complaint

log = logging.getLogger(__name__)

SessionOpener = Callable[[], AbstractAsyncContextManager[AsyncSession]]


def _fields(complaint: Complaint) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, entry in complaint.fields.items():
        if key.startswith("_") or key in PREFILL_KEYS or "value" not in entry:
            continue
        value: FieldValue = entry["value"]
        out[key] = display(key, value)
    return out


async def summarise_case(
    case_id: int, ai: Summariser | None, open_session: SessionOpener, *, timeout_s: float
) -> None:
    if ai is None:
        return
    try:
        async with open_session() as session:
            case = await session.get(Case, case_id)
            if case is None or case.complaint_id is None:
                return
            complaint = await session.get(Complaint, case.complaint_id)
            if complaint is None or not complaint.statement_en:
                return
            inp = SummaryInput(
                statement_en=complaint.statement_en,
                fields=_fields(complaint),
                scam_type=complaint.fields.get("_scam_type", {}).get("value", ""),
                risk=case.risk.value if case.risk else "",
            )
            result = await asyncio.wait_for(ai.summarise(inp), timeout=timeout_s)
            summary = result.summary.strip()
            if not summary:
                return
            case.ai_summary = summary[:1000]
            session.add(CaseEvent(case_id=case.id, actor="system", action="ai_summary_added"))
            await session.commit()
    except Exception as e:
        log.warning("AI summary for case %s not added (%s)", case_id, type(e).__name__)
