"""The emails to a family contact, and sending them.

Three emails, all plain text, with wording from `data/templates/` (keys `family.*`):

- hello: sent when the contact is added, so the first email they get is not an alarm;
- found: a message on the user's phone was judged High or Critical;
- acted: the user told the app they opened the link, shared a code or paid.

An email never holds the message text, a link or a phone number: only the scam type, the time
and the advice to call. The contact's address is never logged, so a failure logs only the kind
of error.
"""

from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import formataddr
from typing import Literal, Protocol
from zoneinfo import ZoneInfo

from app.api.rate_limit import Counters, over_limit
from app.complaints.identity import IdentityCipher
from app.complaints.summary import SessionOpener
from app.config import Settings
from app.data import load_templates
from app.family.contact import get_contact, mark_alerted
from app.schemas import ReplyLanguage, ScamType

log = logging.getLogger(__name__)

Kind = Literal["found", "clicked", "shared", "paid"]

FOUND_COOLDOWN_S = 10 * 60  # a burst of scam messages is one email, not one each
ALERTS_PER_DAY = 10  # per app user, all kinds
SMTP_TIMEOUT_S = 10
SENDER_NAME = "Suraksha-Pay"
_COLOMBO = ZoneInfo("Asia/Colombo")


@dataclass(frozen=True)
class Mail:
    subject: str
    body: str


class Mailer(Protocol):
    async def send(self, *, to: str, mail: Mail) -> None:
        """Hand one email to the mail server, or raise."""
        ...


class SmtpMailer:
    """Sends through the SMTP server in the settings (STARTTLS, or TLS on port 465)."""

    def __init__(self, settings: Settings) -> None:
        self._s = settings

    async def send(self, *, to: str, mail: Mail) -> None:
        msg = EmailMessage()
        msg["From"] = formataddr((SENDER_NAME, self._s.mail_from))
        msg["To"] = to
        msg["Subject"] = mail.subject
        msg.set_content(mail.body)
        await asyncio.to_thread(self._send, msg)

    def _send(self, msg: EmailMessage) -> None:
        s = self._s
        tls = ssl.create_default_context()  # smtplib does not check the certificate by default
        server: smtplib.SMTP
        if s.smtp_port == 465:
            server = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=SMTP_TIMEOUT_S, context=tls)
        else:
            server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=SMTP_TIMEOUT_S)
        with server:
            if s.smtp_port != 465:
                server.starttls(context=tls)
            if s.smtp_username:
                server.login(s.smtp_username, s.smtp_password)
            server.send_message(msg)


def _footer(t: dict[str, str], name: str) -> str:
    return f"{t['family.footer'].format(name=name)}\n\n{t['universal_rule']}"


def _time(when: datetime) -> str:
    local = when.astimezone(_COLOMBO)
    return f"{local.day} {local:%b %Y, %H:%M}"


def hello_mail(lang: ReplyLanguage, *, name: str) -> Mail:
    t = load_templates(lang)
    return Mail(
        subject=t["family.hello.subject"].format(name=name),
        body=f"{t['family.hello.body'].format(name=name)}\n\n{_footer(t, name)}",
    )


def alert_mail(
    lang: ReplyLanguage, *, name: str, kind: Kind, scam_type: ScamType | None, when: datetime
) -> Mail:
    t = load_templates(lang)
    type_label = t.get(f"type.{scam_type.value}" if scam_type else "", t["type.unknown"])
    values = {"name": name, "time": _time(when), "type_label": type_label}
    if kind == "found":
        subject, body = t["family.found.subject"], t["family.found.body"]
    else:
        subject, body = t["family.acted.subject"], t["family.acted.body"]
        values["what"] = t[f"family.acted.{kind}"]
    return Mail(
        subject=subject.format(**values), body=f"{body.format(**values)}\n\n{_footer(t, name)}"
    )


async def _limited(counters: Counters, user_id: int, kind: Kind, check_id: int | None) -> bool:
    if kind == "found":
        if await over_limit(counters, f"rl:family:found:{user_id}", 1, FOUND_COOLDOWN_S):
            return True
    elif await over_limit(counters, f"rl:family:acted:{check_id}:{kind}", 1, 24 * 3600):
        return True  # the same button on the same message is one email
    day = datetime.now(UTC).strftime("%Y%m%d")
    return await over_limit(counters, f"rl:family:day:{user_id}:{day}", ALERTS_PER_DAY, 24 * 3600)


async def send_family_alert(
    user_id: int,
    kind: Kind,
    *,
    scam_type: ScamType | None,
    lang: ReplyLanguage,
    mailer: Mailer,
    cipher: IdentityCipher,
    counters: Counters,
    open_session: SessionOpener,
    check_id: int | None = None,
) -> bool:
    """Email the user's family contact, if they have one and the limits allow. Runs after the
    app has its answer, so it never raises: true only when the mail server took the email."""
    try:
        async with open_session() as session:
            contact = await get_contact(session, cipher, user_id)
            if contact is None or await _limited(counters, user_id, kind, check_id):
                return False
            now = datetime.now(UTC)
            mail = alert_mail(lang, name=contact.name, kind=kind, scam_type=scam_type, when=now)
            await mailer.send(to=contact.email, mail=mail)
            await mark_alerted(session, user_id, now)
            await session.commit()
    except Exception as e:
        # Not log.exception: a mail error's text can hold the contact's address.
        log.error("family alert (%s) not sent for user %s: %s", kind, user_id, type(e).__name__)
        return False
    log.info("family alert (%s) sent for user %s", kind, user_id)
    return True
