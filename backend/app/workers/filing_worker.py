"""Filing agent worker: route -> complaint pack -> draft -> user approval gate -> submit -> track.

Run:  uv run arq app.workers.filing_worker.WorkerSettings

STUB. Rules that must hold when this is built (docs/project-document.md,
"Automated complaint filing"):
- Nothing is sent without the user's approval of the final text (referrals.approved_at).
- NIC and phone number go to an authority only with consent for that filing.
- The demo fills a team-hosted copy of the CERT form; never real government portals.
- The agent never bypasses a captcha; the user solves it and presses Submit.
"""

from __future__ import annotations

import logging
from typing import Any, ClassVar

from app.workers.queue import redis_settings

log = logging.getLogger(__name__)


async def file_referral(ctx: dict[str, Any], referral_id: int) -> None:
    log.info("filing referral %s (not built yet)", referral_id)


class WorkerSettings:
    functions: ClassVar = [file_referral]
    redis_settings = redis_settings()
