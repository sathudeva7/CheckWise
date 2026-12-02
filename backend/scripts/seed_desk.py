"""Seed the Authority Desk demo: admin officers and sample tickets (spec 007 T049).

    uv run python scripts/seed_desk.py            (from backend/; needs the database)
    uv run python scripts/seed_desk.py --officers-only

Everything here is clearly fake test data: invented messages, "Test Citizen" names and made-up
NIC and phone numbers. No real person's details. Running it again adds the officers only once
and adds another batch of sample tickets.

Officers sign in with `Bearer dev:<uid>` when DESK_AUTH=dev. For Firebase, create the same
users in the Firebase console and put their Firebase uid here (or update officers.firebase_uid).
"""

from __future__ import annotations

import argparse
import asyncio
import secrets
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.complaints.draft import draft_hash, template_statement
from app.complaints.identity import IdentityCipher, IdentityUnavailable
from app.complaints.intake import Form
from app.complaints.routing import route
from app.config import get_settings
from app.db import get_sessionmaker
from app.models import (
    Analysis,
    CaseEvent,
    CaseOutcome,
    CaseStatus,
    Channel,
    Complainant,
    ComplaintStatus,
    Message,
    MessageType,
    Officer,
    OfficerRole,
    StatementSource,
    User,
)
from app.schemas import Risk, ScamType, VerdictSource
from app.storage import complaints as store

OFFICERS = [
    ("dev-admin-1", "admin1@desk.demo"),
    ("dev-admin-2", "admin2@desk.demo"),
]

# (scam type, risk, follow-ups, message, district, status, amount, hours ago)
SAMPLES: list[tuple[ScamType, Risk, dict[str, bool], str, str, CaseStatus, int | None, int]] = [
    (
        ScamType.BNK,
        Risk.HIGH,
        {"opened_link": True, "shared_code": True, "sent_money": True},
        "BOC: your account is suspended, verify at http://boc-verify-lk.top",
        "Gampaha",
        CaseStatus.NEW,
        25000,
        2,
    ),
    (
        ScamType.BNK,
        Risk.HIGH,
        {"opened_link": True},
        "BOC alert: confirm your card at http://boc-verify-lk.top today",
        "Colombo",
        CaseStatus.NEW,
        None,
        5,
    ),
    (
        ScamType.OTP,
        Risk.HIGH,
        {"shared_code": True},
        "Hi, I added you to our family Zoom meeting. Send me the 6-digit code you just got.",
        "Kandy",
        CaseStatus.IN_REVIEW,
        None,
        20,
    ),
    (
        ScamType.INV,
        Risk.MEDIUM,
        {"sent_money": True, "used_bank_card": True},
        "Double your money in 7 days with USDT trading. Join now: t.me/fastprofit-lk",
        "Galle",
        CaseStatus.IN_REVIEW,
        180000,
        30,
    ),
    (
        ScamType.LOT,
        Risk.HIGH,
        {"sent_money": True},
        "You won a car! Pay Rs 3,500 customs fee to release it: http://lk-post-parcel.top",
        "Kurunegala",
        CaseStatus.ACTION_TAKEN,
        3500,
        48,
    ),
    (
        ScamType.IMP,
        Risk.HIGH,
        {"sent_money": True, "used_bank_card": True},
        "CID officer here. Your account is linked to money laundering. Pay the fine today.",
        "Jaffna",
        CaseStatus.NEW,
        50000,
        8,
    ),
    (
        ScamType.INS,
        Risk.HIGH,
        {"sent_money": True},
        "Your life policy has matured. Pay a Rs 7,500 processing fee to agent 0761234567.",
        "Matara",
        CaseStatus.NEW,
        7500,
        3,
    ),
    (
        ScamType.JOB,
        Risk.MEDIUM,
        {"sent_money": True},
        "Earn Rs 5,000 a day liking YouTube videos. Registration fee Rs 2,000 to 0771112223.",
        "Batticaloa",
        CaseStatus.CLOSED,
        2000,
        96,
    ),
    (
        ScamType.APK,
        Risk.HIGH,
        {"installed_app": True},
        "Your CEB bill is ready. Download CEB_bill.apk to view it.",
        "Anuradhapura",
        CaseStatus.NEW,
        None,
        1,
    ),
    (
        ScamType.FAM,
        Risk.HIGH,
        {"sent_money": True},
        "Hi, my phone broke, this is my new number. Send Rs 15,000 urgently.",
        "Ratnapura",
        CaseStatus.IN_REVIEW,
        15000,
        12,
    ),
]


async def seed_officers() -> None:
    async with get_sessionmaker()() as s:
        for uid, email in OFFICERS:
            if await s.scalar(select(Officer).where(Officer.firebase_uid == uid)) is None:
                s.add(
                    Officer(
                        firebase_uid=uid,
                        org="Authority Desk (demo)",
                        role=OfficerRole.ADMIN,
                        email=email,
                        active=True,
                    )
                )
        await s.commit()
    for uid, email in OFFICERS:
        print(f"officer {email}: sign in with  Bearer dev:{uid}")


def _indicators(text: str) -> list[dict[str, str]]:
    from app.pipeline.extract import extract

    return [i.model_dump(mode="json") for i in extract(text).indicators]


async def seed_tickets() -> None:
    settings = get_settings()
    try:
        cipher: IdentityCipher | None = IdentityCipher(settings.identity_key)
    except IdentityUnavailable:
        cipher = None
        print("IDENTITY_KEY is not set: sample tickets get no complainant details")
    now = datetime.now(UTC)
    async with get_sessionmaker()() as s:
        for n, (scam, risk, answers, text, district, status, amount, hours) in enumerate(
            SAMPLES, 1
        ):
            created = now - timedelta(hours=hours)
            user = User(
                channel=Channel.APP, channel_user_hash=secrets.token_hex(32), preferred_lang="en"
            )
            s.add(user)
            await s.flush()
            message = Message(
                user_id=user.id,
                type=MessageType.TEXT,
                extracted_text=text,
                origin="sms",
                lang="en",
                created_at=created,
            )
            s.add(message)
            await s.flush()
            analysis = Analysis(
                message_id=message.id,
                scam_type=scam,
                risk=risk,
                red_flags=[],
                source=VerdictSource.GEMINI,
                overrides=[],
                indicators=_indicators(text),
                bank_first=bool(answers.get("sent_money")),
            )
            s.add(analysis)
            await s.flush()
            departments = route(scam, answers)
            complaint = await store.create(
                s,
                user_id=user.id,
                message_id=message.id,
                lang="en",
                scam_type=scam,
                followups=answers,
                departments=departments,
                prefill={
                    "scam_type": scam.value,
                    "origin": "SMS",
                    "received_at": created.strftime("%d %b %Y, %H:%M"),
                    "message": text,
                },
            )
            fields: dict[str, Any] = dict(complaint.fields)
            fields["what_happened"] = {"value": "Sample complaint for the demo.", "by": "user"}
            if amount:
                fields["amount_lost"] = {"value": amount, "by": "helper"}
            complaint.fields = fields
            form = Form(
                scam_type=scam,
                lang="en",
                departments=departments,
                followups=answers,
                fields={k: v for k, v in fields.items() if not k.startswith("_")},
            )
            complaint.statement_en = template_statement(form, "en")
            complaint.statement_source = StatementSource.TEMPLATE
            complaint.draft_hash = draft_hash(complaint.statement_en, None)
            complaint.status = ComplaintStatus.REVIEW
            if cipher:
                s.add(
                    Complainant(
                        complaint_id=complaint.id,
                        name_enc=cipher.encrypt(f"Test Citizen {n}"),
                        nic_enc=cipher.encrypt(f"19917501{n:04d}"),
                        phone_enc=cipher.encrypt(f"+9477000{n:04d}"),
                        district=district,
                        consent_at=created,
                    )
                )
                await s.flush()
            case = await store.submit(
                s,
                complaint=complaint,
                analysis=analysis,
                risk=store.ticket_risk(
                    risk, answers, ("opened_link", "shared_code", "installed_app", "sent_money")
                ),
                not_judged_scam=False,
                suggested_department=None,
                now=created,
            )
            case.created_at = created
            case.district = district
            if status != CaseStatus.NEW:
                case.status = status
                s.add(
                    CaseEvent(
                        case_id=case.id,
                        actor="admin1@desk.demo",
                        action="status_changed",
                        note=f"New -> {status.value}",
                    )
                )
            if status == CaseStatus.CLOSED:
                case.outcome = CaseOutcome.RESOLVED
                case.closed_at = now
            depts = ",".join(departments)
            print(f"ticket {case.ref_no}: {scam.value} {case.risk} {depts} {status.value}")
        await s.commit()


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--officers-only", action="store_true")
    args = parser.parse_args()
    await seed_officers()
    if not args.officers_only:
        await seed_tickets()


if __name__ == "__main__":
    asyncio.run(main())
