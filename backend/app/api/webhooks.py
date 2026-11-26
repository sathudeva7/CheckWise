"""Chat channel webhooks. Verify, enqueue, answer fast; the AI worker does the rest."""

from __future__ import annotations

import hmac
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.deps import get_queue, settings_dep
from app.config import Settings
from app.workers.queue import PROCESS_UPDATE, Queue, job_id_for

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/telegram")
async def telegram_webhook(
    update: dict[str, Any],
    settings: Annotated[Settings, Depends(settings_dep)],
    queue: Annotated[Queue, Depends(get_queue)],
    secret: Annotated[str | None, Header(alias="X-Telegram-Bot-Api-Secret-Token")] = None,
) -> dict[str, bool]:
    expected = settings.telegram_webhook_secret
    if not expected:
        # Fail closed: never accept updates when no secret is configured.
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "webhook secret not configured")
    if secret is None or not hmac.compare_digest(secret, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "bad secret token")
    update_id = update.get("update_id")
    if not isinstance(update_id, int):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "missing update_id")
    await queue.enqueue_job(PROCESS_UPDATE, "tg", update, _job_id=job_id_for("tg", update_id))
    return {"ok": True}


@router.post("/whatsapp")
async def whatsapp_webhook() -> None:
    # Pilot: verify Meta's X-Hub-Signature-256 before enqueueing.
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "WhatsApp channel is a pilot feature")
