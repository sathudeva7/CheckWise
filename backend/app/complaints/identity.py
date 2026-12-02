"""Complainant identity: name, NIC, phone and district (spec 007 FR-015, FR-016; research R8).

- Given only for one complaint, with consent.
- Encrypted with Fernet; the key comes from settings.identity_key. With no key, the identity
  routes answer 503 and nothing is stored in plain text.
- Never passed to any Gemini call: the functions in app/complaints/gemini.py have no parameter
  for it.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from cryptography.fernet import Fernet
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Case, CaseEvent, CaseStatus, Complainant, Complaint

DISTRICTS = (
    "Ampara", "Anuradhapura", "Badulla", "Batticaloa", "Colombo", "Galle", "Gampaha",
    "Hambantota", "Jaffna", "Kalutara", "Kandy", "Kegalle", "Kilinochchi", "Kurunegala",
    "Mannar", "Matale", "Matara", "Monaragala", "Mullaitivu", "Nuwara Eliya", "Polonnaruwa",
    "Puttalam", "Ratnapura", "Trincomalee", "Vavuniya",
)  # fmt: skip

_OLD_NIC = re.compile(r"^\d{9}[VX]$")
_NEW_NIC = re.compile(r"^(?:19|20)\d{10}$")


class IdentityError(ValueError):
    def __init__(self, field: str) -> None:
        super().__init__(f"invalid {field}")
        self.field = field


class IdentityUnavailable(RuntimeError):
    """No identity key is configured: refuse rather than store plain text."""


class IdentityCipher:
    def __init__(self, key: str) -> None:
        if not key:
            raise IdentityUnavailable("IDENTITY_KEY is not set")
        self._fernet = Fernet(key.encode())

    def encrypt(self, value: str) -> bytes:
        return self._fernet.encrypt(value.encode())

    def decrypt(self, blob: bytes) -> str:
        return self._fernet.decrypt(blob).decode()


def _nic(raw: str) -> str:
    nic = raw.strip().upper().replace(" ", "")
    if _OLD_NIC.match(nic):
        day = int(nic[2:5])
    elif _NEW_NIC.match(nic):
        day = int(nic[4:7])
    else:
        raise IdentityError("nic")
    if not (1 <= day <= 366 or 501 <= day <= 866):
        raise IdentityError("nic")
    return nic


def _phone(raw: str) -> str:
    digits = re.sub(r"[\s\-()]", "", raw.strip())
    if digits.startswith("+94"):
        national = digits[3:]
    elif digits.startswith("0"):
        national = digits[1:]
    else:
        raise IdentityError("phone")
    if not re.fullmatch(r"[1-9]\d{8}", national):
        raise IdentityError("phone")
    return "+94" + national


def normalise_identity(*, name: str, nic: str, phone: str, district: str) -> dict[str, str]:
    clean_name = " ".join(name.split())
    if not 2 <= len(clean_name) <= 100:
        raise IdentityError("name")
    if district not in DISTRICTS:
        raise IdentityError("district")
    return {"name": clean_name, "nic": _nic(nic), "phone": _phone(phone), "district": district}


# --- Deletion (FR-036) and retention (research R13) -------------------------------------------

RETENTION_DAYS = 180


async def delete_for_user(session: AsyncSession, user_id: int) -> list[int]:
    """Delete every complainant row of this user's complaints; returns the affected case ids.

    Each case gets an `identity_deleted_by_user` event, so the admin sees why the details are
    gone. The caller commits.
    """
    rows = (
        await session.execute(
            select(Complainant.complaint_id, Case.id)
            .join(Complaint, Complaint.id == Complainant.complaint_id)
            .outerjoin(Case, Case.complaint_id == Complaint.id)
            .where(Complaint.user_id == user_id)
        )
    ).all()
    if not rows:
        return []
    await session.execute(
        delete(Complainant).where(Complainant.complaint_id.in_([r[0] for r in rows]))
    )
    case_ids = [r[1] for r in rows if r[1] is not None]
    for case_id in case_ids:
        session.add(CaseEvent(case_id=case_id, actor="citizen", action="identity_deleted_by_user"))
    await session.flush()
    return case_ids


async def expire_closed(session: AsyncSession, *, now: datetime | None = None) -> int:
    """Delete identity 180 days after its ticket was closed. Returns how many. Caller commits."""
    cutoff = (now or datetime.now(UTC)) - timedelta(days=RETENTION_DAYS)
    old = select(Case.complaint_id).where(
        Case.status == CaseStatus.CLOSED,
        Case.closed_at.is_not(None),
        Case.closed_at < cutoff,
        Case.complaint_id.is_not(None),
    )
    result = await session.execute(delete(Complainant).where(Complainant.complaint_id.in_(old)))
    return int(getattr(result, "rowcount", 0) or 0)
