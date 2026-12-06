"""The family contact an app user chose (owner decision 2026-12-06).

- One per app user: a name (what the contact calls the user, such as "Appa") and an email.
- Set and removed only from the user's own phone. The contact is not asked to confirm; the
  first email tells them who added them and how to stop the emails.
- Encrypted with the identity key (the same Fernet key as complainants' details). With no key
  nothing is stored.
- Never logged and never passed to Gemini. The name goes into an email to an address the user
  typed, so it may hold only letters: no digits, links or punctuation that could turn our email
  into someone else's message.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

from cryptography.fernet import InvalidToken
from sqlalchemy import delete, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.complaints.identity import IdentityCipher
from app.models import FamilyContact

MAX_NAME = 40
MAX_EMAIL = 254
_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
_NAME_EXTRA = frozenset(" '-‌‍")  # the joiners are part of Sinhala and Tamil spelling


class ContactError(ValueError):
    def __init__(self, field: str) -> None:
        super().__init__(f"invalid {field}")
        self.field = field


@dataclass(frozen=True)
class Contact:
    name: str
    email: str
    last_alert_at: datetime | None = None


def clean_name(raw: str) -> str:
    """Letters in any script, spaces, apostrophes and hyphens; 1 to 40 characters."""
    name = " ".join(unicodedata.normalize("NFC", raw).split())
    ok = all(c in _NAME_EXTRA or unicodedata.category(c)[0] in "LM" for c in name)
    if not name or len(name) > MAX_NAME or not ok or not any(c.isalpha() for c in name):
        raise ContactError("name")
    return name


def clean_email(raw: str) -> str:
    email = raw.strip()
    if len(email) > MAX_EMAIL or not _EMAIL.match(email) or ".." in email:
        raise ContactError("email")
    return email


async def get_contact(
    session: AsyncSession, cipher: IdentityCipher, user_id: int
) -> Contact | None:
    row = await session.get(FamilyContact, user_id)
    if row is None:
        return None
    try:
        return Contact(
            name=cipher.decrypt(row.name_enc),
            email=cipher.decrypt(row.email_enc),
            last_alert_at=row.last_alert_at,
        )
    except InvalidToken:
        return None  # saved under another key: unreadable, so treated as not set


async def save_contact(
    session: AsyncSession, cipher: IdentityCipher, user_id: int, *, name: str, email: str
) -> Contact:
    """Set or replace the user's family contact. The caller commits."""
    contact = Contact(name=clean_name(name), email=clean_email(email))
    values = {
        "name_enc": cipher.encrypt(contact.name),
        "email_enc": cipher.encrypt(contact.email),
        "last_alert_at": None,
    }
    stmt = insert(FamilyContact).values(user_id=user_id, **values)
    await session.execute(
        stmt.on_conflict_do_update(index_elements=[FamilyContact.user_id], set_=values)
    )
    return contact


async def delete_contact(session: AsyncSession, user_id: int) -> None:
    """Remove the user's family contact, if there is one. The caller commits."""
    await session.execute(delete(FamilyContact).where(FamilyContact.user_id == user_id))


async def mark_alerted(session: AsyncSession, user_id: int, when: datetime) -> None:
    """Record that an alert email was accepted for sending. The caller commits."""
    await session.execute(
        update(FamilyContact).where(FamilyContact.user_id == user_id).values(last_alert_at=when)
    )
