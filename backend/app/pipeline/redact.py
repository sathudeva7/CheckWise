"""Step 1: receive and redact.

Mask secrets the user sent (OTP, PIN, CVV, password, full card number, NIC number) BEFORE
the text is stored or sent to Gemini. Card and NIC numbers keep their last 4 digits so a user
or officer can still tell which one it was (NIC: spec 007 research R4b). OTPs, PINs, CVVs and
passwords are masked completely: keeping 4 digits of a 6-digit OTP would leak most of it.

Phone numbers, account numbers, amounts and URLs are NOT secrets here: they are the
scam indicators the rest of the pipeline needs, so they are left alone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# 13-19 digits, optionally grouped with spaces or dashes (card-number shaped).
_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
# The way cards are printed: four groups of 4, or 4-6-5 (AMEX), split by spaces or dashes. A number
# written like this is masked even when its check digit is wrong (a mistyped or made-up card).
_CARD_LAYOUT_RE = re.compile(r"\d{4}[ -]\d{4}[ -]\d{4}[ -]\d{4}|\d{4}[ -]\d{6}[ -]\d{5}")

# Sri Lankan NIC: old (9 digits + V/X) or new (12 digits, starting with the birth year 19xx or
# 20xx). The day-of-year part is checked in code (001-366, or 501-866 for women), so most
# other 12-digit numbers, such as account numbers, are left alone.
_NIC_RE = re.compile(r"(?<![0-9A-Za-z])(?:\d{9}[VvXx]|(?:19|20)\d{10})(?![0-9A-Za-z])")

# Keywords that introduce a one-time code or PIN. Sinhala/Tamil words are listed
# without \b because word boundaries are unreliable around combining marks.
_SECRET_WORDS_LATIN = (
    r"one[- ]time (?:password|code)|verification code|security code|otp|pin|cvv|cvc|passcode|code"
)
_SECRET_WORDS_LOCAL = r"කේතය|රහස් අංකය|குறியீடு|ஓடிபி"
_SECRET_BEFORE_RE = re.compile(
    rf"(?i)(?P<word>\b(?:{_SECRET_WORDS_LATIN})\b|{_SECRET_WORDS_LOCAL})"
    r"(?P<gap>[^0-9\n]{0,25}?)(?P<secret>(?<![\d•])(?<!\d[ -])\d{3,8}(?![ -]?\d))"
)
_SECRET_AFTER_RE = re.compile(
    r"(?i)(?P<secret>(?<![\d•])(?<!\d[ -])\d{4,8}(?![ -]?\d))(?P<gap>[^0-9\n]{0,20}?)"
    rf"(?P<word>\b(?:{_SECRET_WORDS_LATIN})\b|{_SECRET_WORDS_LOCAL})"
)
_PASSWORD_RE = re.compile(
    r"(?i)(?P<word>\b(?:password|passwd|pwd)\b|මුරපදය|கடவுச்சொல்)\s*[:=\-]?\s*(?P<secret>\S+)"
)


@dataclass(frozen=True)
class RedactionResult:
    text: str
    redacted: list[str] = field(default_factory=list)  # kinds masked, for the audit log


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _nic_day_ok(nic: str) -> bool:
    digits = re.sub(r"\D", "", nic)
    day = int(digits[2:5]) if len(digits) == 9 else int(digits[4:7])
    return 1 <= day <= 366 or 501 <= day <= 866


def _secret_label(word: str) -> str:
    w = word.lower()
    if "pin" in w or "රහස්" in w:
        return "[PIN REDACTED]"
    if "cvv" in w or "cvc" in w:
        return "[CVV REDACTED]"
    return "[OTP REDACTED]"


def redact(text: str) -> RedactionResult:
    kinds: list[str] = []

    def mask_card(m: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", m.group(0))
        if not _luhn_ok(digits) and not _CARD_LAYOUT_RE.fullmatch(m.group(0)):
            return m.group(0)  # not a card; may be an account number (an indicator)
        kinds.append("card")
        return f"[CARD ••••{digits[-4:]}]"

    def mask_nic(m: re.Match[str]) -> str:
        if not _nic_day_ok(m.group(0)):
            return m.group(0)
        kinds.append("nic")
        digits = re.sub(r"\D", "", m.group(0))
        return f"[NIC ••••{digits[-4:]}]"

    def mask_before(m: re.Match[str]) -> str:
        kinds.append("otp_pin")
        return f"{m.group('word')}{m.group('gap')}{_secret_label(m.group('word'))}"

    def mask_after(m: re.Match[str]) -> str:
        kinds.append("otp_pin")
        return f"{_secret_label(m.group('word'))}{m.group('gap')}{m.group('word')}"

    def mask_password(m: re.Match[str]) -> str:
        kinds.append("password")
        return f"{m.group('word')}: [PASSWORD REDACTED]"

    out = _CARD_RE.sub(mask_card, text)
    out = _NIC_RE.sub(mask_nic, out)
    out = _SECRET_BEFORE_RE.sub(mask_before, out)
    out = _SECRET_AFTER_RE.sub(mask_after, out)
    out = _PASSWORD_RE.sub(mask_password, out)
    return RedactionResult(text=out, redacted=kinds)
