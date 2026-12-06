"""The family alert emails (app/family/alert.py): what they say and what they never hold."""

import re
from datetime import UTC, datetime

import pytest

from app.family.alert import Kind, alert_mail, hello_mail
from app.schemas import ReplyLanguage, ScamType

WHEN = datetime(2026, 12, 6, 8, 35, tzinfo=UTC)  # 14:05 in Sri Lanka
UNIVERSAL = "no bank, police officer or CBSL will ever ask for your OTP, PIN or CVV"
_LINK = re.compile(r"https?://|www\.", re.IGNORECASE)
_PHONE_LIKE = re.compile(r"\+?\d[\d\s-]{6,}\d")


def test_the_found_email_names_the_person_the_type_and_the_time() -> None:
    mail = alert_mail("en", name="Appa", kind="found", scam_type=ScamType.BNK, when=WHEN)
    assert "Appa" in mail.subject
    assert "6 Dec 2026, 14:05 (Sri Lanka time)" in mail.body
    assert "Type: fake bank message or link (phishing)" in mail.body
    assert "call Appa now" in mail.body
    assert "bank first" in mail.body
    assert UNIVERSAL in mail.body
    assert "ask Appa to remove you" in mail.body  # how to stop the emails


@pytest.mark.parametrize(
    ("kind", "what"),
    [("clicked", "opened the link"), ("shared", "shared a code"), ("paid", "sent money")],
)
def test_the_acted_email_says_what_the_person_did(kind: Kind, what: str) -> None:
    mail = alert_mail("en", name="Appa", kind=kind, scam_type=ScamType.OTP, when=WHEN)
    assert mail.subject.startswith("Urgent")
    assert f"Appa told Suraksha-Pay that they {what}" in mail.body
    assert UNIVERSAL in mail.body


def test_an_unknown_scam_type_is_not_given_a_name() -> None:
    mail = alert_mail("en", name="Appa", kind="found", scam_type=None, when=WHEN)
    assert "Type: not sure" in mail.body


@pytest.mark.parametrize("lang", ["en", "si", "ta"])
@pytest.mark.parametrize("kind", ["found", "clicked", "shared", "paid"])
def test_no_email_holds_a_link_or_a_phone_number(lang: ReplyLanguage, kind: Kind) -> None:
    mails = [
        hello_mail(lang, name="Appa"),
        alert_mail(lang, name="Appa", kind=kind, scam_type=ScamType.BNK, when=WHEN),
    ]
    for mail in mails:
        text = f"{mail.subject}\n{mail.body}".replace("6 Dec 2026, 14:05", "")
        assert not _LINK.search(text)
        assert not _PHONE_LIKE.search(text)
        assert "{" not in text  # every placeholder was filled
        assert not re.search(r"\bsafe\b", text, re.IGNORECASE)


def test_the_hello_email_says_who_added_them_and_asks_for_nothing() -> None:
    mail = hello_mail("en", name="Appa")
    assert "Appa added you" in mail.subject
    assert "You do not need to do anything now" in mail.body
    assert "ask Appa to remove you" in mail.body
