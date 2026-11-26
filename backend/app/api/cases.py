"""Officer dashboard API. STUB: every route returns 501 until built.

Contract: docs/project-document.md, "API endpoints". Officers sign in with Firebase;
bank officers see only their own bank's cases, and every view is logged.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

router = APIRouter(tags=["dashboard"])


def _not_built() -> HTTPException:
    return HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "not built yet")


@router.get("/cases")
async def list_cases() -> None:
    raise _not_built()


@router.get("/cases/{case_id}")
async def get_case(case_id: int) -> None:
    raise _not_built()


@router.get("/stats/trends")
async def trends() -> None:
    raise _not_built()


@router.get("/indicators/{value}")
async def indicator_seen(value: str) -> None:
    raise _not_built()
