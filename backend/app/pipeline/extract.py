"""Step 2a: pre-extract indicators with regex.

Finds URLs, domains, Sri Lankan phone numbers, account numbers, LKR amounts and
.apk file names. These are facts taken straight from the message, so they are
safe to show back to the user and to store, and they work even when Gemini is down.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from app.schemas import Indicator, IndicatorKind

_TLDS = (
    "lk|com|net|org|info|xyz|top|online|site|app|link|io|co|me|live|club|shop|vip|cc|in|biz|"
    "click|support|help|tk|ml|ga|cf|gq|buzz|icu"
)
_URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"']+")
_BARE_DOMAIN_RE = re.compile(
    r"(?i)(?<![@\w.-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    rf"(?:{_TLDS})\b(?:/[^\s<>\"']*)?"
)
_PHONE_RE = re.compile(
    r"(?<![\d+])(?:\+94|0094|0)[\s-]?(?P<area>7\d|[1-9]\d)[\s-]?(?P<a>\d{3})[\s-]?(?P<b>\d{4})(?!\d)"
)
_ACCOUNT_RE = re.compile(
    r"(?i)(?:\baccount\b(?:\s*(?:no|number|#))?|\bacc(?:t)?\.?(?:\s*no)?|\ba/c\b|ගිණුම|கணக்கு)"
    r"[^0-9\n]{0,20}(?P<num>(?:\d[ -]?){7,17}\d)(?!\d)"
)
_AMOUNT_RE = re.compile(
    r"(?i)(?:\brs\.?|\blkr|රු\.?|ரூ\.?)\s?(?P<num>\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?"
)
_APK_RE = re.compile(r"(?i)[\w\-.()඀-෿஀-௿]+\.apk\b")

_TRAILING_PUNCT = ".,;:!?)]}'\""


@dataclass(frozen=True)
class ExtractedFacts:
    indicators: list[Indicator] = field(default_factory=list)
    domains: list[str] = field(default_factory=list)

    def values(self, kind: IndicatorKind) -> list[str]:
        return [i.value for i in self.indicators if i.kind == kind]


def _domain_of(url: str) -> str | None:
    candidate = url if "://" in url else f"http://{url}"
    host = urlsplit(candidate).hostname
    if not host:
        return None
    host = host.lower()
    return host[4:] if host.startswith("www.") else host


def normalise_phone(match: re.Match[str]) -> str:
    return f"+94{match.group('area')}{match.group('a')}{match.group('b')}"


def _dedupe(items: list[Indicator]) -> list[Indicator]:
    seen: set[tuple[IndicatorKind, str]] = set()
    out: list[Indicator] = []
    for item in items:
        key = (item.kind, item.value)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def extract(text: str) -> ExtractedFacts:
    found: list[Indicator] = []
    domains: list[str] = []

    urls = [m.group(0).rstrip(_TRAILING_PUNCT) for m in _URL_RE.finditer(text)]
    covered = " ".join(urls)
    for m in _BARE_DOMAIN_RE.finditer(text):
        bare = m.group(0).rstrip(_TRAILING_PUNCT)
        if bare not in covered:
            urls.append(bare)
    for url in urls:
        found.append(Indicator(kind=IndicatorKind.URL, value=url))
        domain = _domain_of(url)
        if domain and domain not in domains:
            domains.append(domain)

    for m in _PHONE_RE.finditer(text):
        found.append(Indicator(kind=IndicatorKind.PHONE, value=normalise_phone(m)))

    for m in _ACCOUNT_RE.finditer(text):
        found.append(Indicator(kind=IndicatorKind.ACCOUNT, value=re.sub(r"\D", "", m.group("num"))))

    for m in _AMOUNT_RE.finditer(text):
        found.append(
            Indicator(kind=IndicatorKind.AMOUNT, value=f"LKR {m.group('num').replace(',', '')}")
        )

    for m in _APK_RE.finditer(text):
        found.append(Indicator(kind=IndicatorKind.APP, value=m.group(0)))

    return ExtractedFacts(indicators=_dedupe(found), domains=domains)
