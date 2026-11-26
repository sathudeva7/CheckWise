"""Which language to reply in (research R6).

Native script is decided in code because it is exact and works without Gemini. Only Latin-script
text needs the model, to tell Singlish and Tanglish from English (spec 001: Singlish gets Sinhala
script, Tanglish gets Tamil script).
"""

from __future__ import annotations

from app.schemas import Language, ReplyLanguage

_MIN_LETTERS = 3


def _counts(text: str) -> tuple[int, int, int]:
    si = ta = en = 0
    for ch in text:
        cp = ord(ch)
        if 0x0D80 <= cp <= 0x0DFF:
            si += 1
        elif 0x0B80 <= cp <= 0x0BFF:
            ta += 1
        elif ch.isascii() and ch.isalpha():
            en += 1
    return si, ta, en


def script_language(text: str) -> ReplyLanguage | None:
    """The script most of the message is written in, or None if there are too few letters."""
    si, ta, en = _counts(text)
    if si + ta + en < _MIN_LETTERS:
        return None
    if si >= ta and si >= en:
        return "si"
    if ta >= en:
        return "ta"
    return "en"


_FROM_MODEL: dict[Language, ReplyLanguage] = {
    Language.SI: "si",
    Language.SI_LATN: "si",
    Language.TA: "ta",
    Language.TA_LATN: "ta",
    Language.EN: "en",
}


def pick_reply_language(text: str, model_language: Language | None) -> ReplyLanguage:
    script = script_language(text)
    if script in ("si", "ta"):
        return script
    if model_language is not None:
        return _FROM_MODEL[model_language]
    return "en"
