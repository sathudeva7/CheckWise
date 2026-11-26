"""Step 2b: pattern rules for the most dangerous scripts.

Rules are deterministic and auditable. Each hit carries the exact text it matched as
evidence, so a rule can never invent a red flag. Rules can RAISE the final risk but
never lower it (see guard.py). They also give a useful basic verdict on their own
when Gemini is unavailable.

To add a rule: add a `Rule` to RULES, then add a test in tests/test_rules.py with a
real-looking message that should match and a genuine one that should not.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.schemas import ModelRisk, RedFlag, ScamType


@dataclass(frozen=True)
class Rule:
    id: str
    scam_type: ScamType | None  # None = a soft signal that does not imply a type
    risk: ModelRisk
    flag: str
    all_of: tuple[re.Pattern[str], ...]  # every pattern must match somewhere in the text


@dataclass(frozen=True)
class RuleHit:
    rule_id: str
    scam_type: ScamType | None
    risk: ModelRisk
    red_flag: RedFlag


def _p(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


RULES: tuple[Rule, ...] = (
    Rule(
        id="meeting_code",
        scam_type=ScamType.OTP,
        risk=ModelRisk.HIGH,
        flag="Asks for a code to 'join a meeting': this is how WhatsApp accounts are hijacked",
        all_of=(_p(r"\b(zoom|meeting|meet|join)\b"), _p(r"\b(code|otp|6[- ]digit)\b")),
    ),
    Rule(
        id="authority_demand",
        scam_type=ScamType.IMP,
        risk=ModelRisk.HIGH,
        flag="Claims to be the CID, Police or Central Bank and asks for money or codes",
        all_of=(
            _p(r"\b(cid|police|cbsl|central bank|officer)\b|පොලිස|பொலிஸ்"),
            _p(r"\b(pay|transfer|usdt|safe account|otp|pin|cvv|deposit|fine)\b"),
        ),
    ),
    Rule(
        id="apk_file",
        scam_type=ScamType.APK,
        risk=ModelRisk.HIGH,
        flag="Contains an .apk app file: installing it can let scammers read your bank OTPs",
        all_of=(_p(r"\.apk\b"),),
    ),
    Rule(
        id="credential_request",
        scam_type=ScamType.OTP,
        risk=ModelRisk.HIGH,
        flag="Asks you to share an OTP, PIN, CVV or password",
        all_of=(
            _p(r"\b(share|send|give|tell|provide|enter|reply with)\b"),
            _p(r"\b(otp|pin|cvv|password|one[- ]time)\b"),
        ),
    ),
    Rule(
        id="advance_fee",
        scam_type=ScamType.LOT,
        risk=ModelRisk.HIGH,
        flag="Asks for a fee before you can receive a prize, parcel or gift",
        all_of=(
            _p(
                r"\b(customs|processing|registration|clearance|delivery|release)\s+(fee|charge|tax)\b"
            ),
            _p(r"\b(won|winner|prize|lottery|parcel|gift|reward)\b"),
        ),
    ),
    Rule(
        id="urgency",
        scam_type=None,
        risk=ModelRisk.MEDIUM,
        flag="Pressures you to act immediately",
        all_of=(
            _p(
                r"\b(urgent|immediately|within 24 hours|suspended|blocked|deactivated"
                r"|last chance)\b"
            ),
        ),
    ),
)

# A genuine bank OTP SMS tells you NOT to share it. This must not trip credential_request.
_DO_NOT_SHARE = _p(r"\b(do not|don't|never)\s+(share|disclose|give)\b")


def _evidence(rule: Rule, text: str) -> str:
    """Quote the first pattern's match, widened to the surrounding words."""
    m = rule.all_of[0].search(text)
    assert m is not None
    start = max(0, m.start() - 30)
    end = min(len(text), m.end() + 30)
    return text[start:end].strip()


def run_rules(text: str) -> list[RuleHit]:
    hits: list[RuleHit] = []
    for rule in RULES:
        if not all(p.search(text) for p in rule.all_of):
            continue
        if rule.id == "credential_request" and _DO_NOT_SHARE.search(text):
            continue
        hits.append(
            RuleHit(
                rule_id=rule.id,
                scam_type=rule.scam_type,
                risk=rule.risk,
                red_flag=RedFlag(flag=rule.flag, evidence=_evidence(rule, text)),
            )
        )
    return hits
