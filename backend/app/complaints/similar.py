"""Tickets that share an indicator (spec 007 FR-032; research R11).

Two tickets are similar when their checks found the same link, domain, phone number or account.
Plain SQL over analyses.indicators (jsonb): no AI.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

KINDS = ("url", "domain", "phone", "account")


@dataclass(frozen=True)
class Indicator:
    kind: str
    value: str
    other_tickets: int


@dataclass(frozen=True)
class Similar:
    id: int
    ref_no: str
    shared: str


_INDICATORS = text(
    """
    SELECT DISTINCT ind->>'kind' AS kind, ind->>'value' AS value
    FROM cases c
    JOIN analyses a ON a.id = c.analysis_id
    CROSS JOIN LATERAL jsonb_array_elements(a.indicators) AS ind
    WHERE c.id = :case_id AND ind->>'kind' = ANY(:kinds)
    """
)

_SHARED = text(
    """
    SELECT c.id, c.ref_no, ind->>'value' AS value
    FROM cases c
    JOIN analyses a ON a.id = c.analysis_id
    CROSS JOIN LATERAL jsonb_array_elements(a.indicators) AS ind
    WHERE c.id <> :case_id AND ind->>'value' = ANY(:values) AND ind->>'kind' = ANY(:kinds)
    ORDER BY c.id DESC
    """
)


async def indicators_and_similar(
    session: AsyncSession, case_id: int, *, limit: int = 10
) -> tuple[list[Indicator], list[Similar]]:
    rows = (await session.execute(_INDICATORS, {"case_id": case_id, "kinds": list(KINDS)})).all()
    values = [r.value for r in rows]
    if not values:
        return [], []
    shared = (
        await session.execute(_SHARED, {"case_id": case_id, "values": values, "kinds": list(KINDS)})
    ).all()
    counts: dict[str, set[int]] = {}
    similar: dict[int, Similar] = {}
    for r in shared:
        counts.setdefault(r.value, set()).add(r.id)
        if r.id not in similar:
            similar[r.id] = Similar(id=r.id, ref_no=r.ref_no, shared=r.value)
    indicators = [
        Indicator(kind=r.kind, value=r.value, other_tickets=len(counts.get(r.value, ())))
        for r in rows
    ]
    return indicators, list(similar.values())[:limit]


_TOP = text(
    """
    SELECT ind->>'kind' AS kind, ind->>'value' AS value, COUNT(DISTINCT c.id) AS tickets
    FROM cases c
    JOIN analyses a ON a.id = c.analysis_id
    CROSS JOIN LATERAL jsonb_array_elements(a.indicators) AS ind
    WHERE c.complaint_id IS NOT NULL AND ind->>'kind' = ANY(:kinds)
      AND c.created_at >= :since AND c.created_at < :until
    GROUP BY 1, 2
    ORDER BY tickets DESC, value
    LIMIT :limit
    """
)


async def top_indicators(
    session: AsyncSession, *, since: object, until: object, limit: int = 10
) -> list[dict[str, object]]:
    rows = (
        await session.execute(
            _TOP, {"kinds": list(KINDS), "since": since, "until": until, "limit": limit}
        )
    ).all()
    return [{"kind": r.kind, "value": r.value, "tickets": int(r.tickets)} for r in rows]
