"""The on-device filter: does a message need a check at all? (spec 003 FR-001–FR-003)

Runs on the phone, before anything leaves it. Its only job is "needs a check" or "kept back"; it
never says a message is safe and never lowers a risk. It is tuned to pass on almost every scam: a
genuine message passed on only costs one check, while a scam kept back gets no warning at all.

The patterns are the server's own, never a hand-copied list (constitution V):
- every indicator pattern in `extract.py` (link, bare domain, phone, account, amount, `.apk`);
- every rule in `rules.py`, matched as a whole (all of its patterns and its exceptions, like the
  rule itself): a full-rule hit makes the phone alert at once, so it must mean what the server's
  rule means;
- the code-word and authority-word patterns of the rules on their own (`word.*`), so "share the
  OTP" or "CID officer" is checked even when the rest of a rule does not match;
- the card-number pattern of `redact.py`.

`scripts/export_mobile_patterns.py` writes these to `mobile/src/filter/patterns.ts` for the
phone; `tests/test_device_filter.py` fails when that file is out of date.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.pipeline import extract, redact, rules


@dataclass(frozen=True)
class FilterPattern:
    id: str  # sent to the server as a device hit (spec 002 `device_hits`)
    all_of: tuple[re.Pattern[str], ...]  # every pattern must match
    none_of: tuple[re.Pattern[str], ...] = ()  # and none of these (a rule's exceptions)


def _rule(rule_id: str) -> rules.Rule:
    return next(r for r in rules.RULES if r.id == rule_id)


def filter_patterns() -> tuple[FilterPattern, ...]:
    out = [
        FilterPattern("extract.url", (extract._URL_RE,)),
        FilterPattern("extract.domain", (extract._BARE_DOMAIN_RE,)),
        FilterPattern("extract.phone", (extract._PHONE_RE,)),
        FilterPattern("extract.account", (extract._ACCOUNT_RE,)),
        FilterPattern("extract.amount", (extract._AMOUNT_RE,)),
        FilterPattern("extract.apk", (extract._APK_RE,)),
    ]
    out.extend(FilterPattern(f"rule.{r.id}", r.all_of, r.none_of) for r in rules.RULES)
    out.extend(
        [
            # "code", "OTP", "6-digit": the second half of the meeting-code rule.
            FilterPattern("word.code", (_rule("meeting_code").all_of[1],)),
            # "OTP", "PIN", "CVV", "password": the second half of the credential rule.
            FilterPattern("word.credential", (_rule("credential_request").all_of[1],)),
            # "CID", "police", "CBSL", "officer": the first half of the authority rule.
            FilterPattern("word.authority", (_rule("authority_demand").all_of[0],)),
            FilterPattern("redact.card", (redact._CARD_RE,)),
        ]
    )
    return tuple(out)


_PATTERNS = filter_patterns()


def filter_hits(text: str) -> list[str]:
    """Ids of the patterns that match; empty means the message stays on the phone."""
    return [
        p.id
        for p in _PATTERNS
        if all(rx.search(text) for rx in p.all_of) and not any(rx.search(text) for rx in p.none_of)
    ]


def needs_check(text: str) -> bool:
    return bool(filter_hits(text))
