"""POST /analyse: run the pipeline on one text message and return the verdict and reply.

Internal endpoint for the eval scorer, the dashboard demo and debugging.
TODO: protect with an internal token before any public deployment.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_analyser, get_directory, settings_dep
from app.config import Settings
from app.data import Contact
from app.pipeline.analyse import Analyser
from app.pipeline.check import check_text
from app.pipeline.respond import build_reply
from app.schemas import Verdict

router = APIRouter(tags=["analyse"])


class AnalyseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    prior_user_acted: bool = False


class AnalyseResponse(BaseModel):
    verdict: Verdict
    reply: str
    redacted_text: str
    latency_ms: int


@router.post("/analyse")
async def analyse(
    body: AnalyseRequest,
    analyser: Annotated[Analyser | None, Depends(get_analyser)],
    directory: Annotated[tuple[Contact, ...], Depends(get_directory)],
    settings: Annotated[Settings, Depends(settings_dep)],
) -> AnalyseResponse:
    result = await check_text(
        body.text,
        analyser=analyser,
        timeout_s=settings.gemini_timeout_s,
        prior_user_acted=body.prior_user_acted,
    )
    return AnalyseResponse(
        verdict=result.verdict,
        reply=build_reply(result.verdict, directory=directory),
        redacted_text=result.redacted_text,
        latency_ms=result.latency_ms,
    )
