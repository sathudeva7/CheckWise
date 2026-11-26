"""Step 6: build the reply from pre-reviewed template blocks.

Rules this module guarantees (tests/test_respond.py):
- A rules-only verdict always carries the "Basic check (AI unavailable)" label.
- Contacts and phone numbers come only from the directory, never from the model.
- When the bank comes first, the bank step appears before any other contact.
- Every reply ends with the universal OTP / PIN / CVV rule.
- No reply ever says a message is "100% safe".

Gemini will later fill only the "why" lines (the red flags); everything else is fixed text.
"""

from __future__ import annotations

from app.data import Contact, load_templates
from app.schemas import Language, Risk, Verdict, VerdictSource

MAX_RED_FLAGS_SHOWN = 3

# Singlish / Tanglish readers get English until reviewed romanised templates exist.
_TEMPLATE_LANG = {Language.SI: "si", Language.TA: "ta"}


def _contact_line(c: Contact) -> str:
    parts = [c.org]
    if c.phones:
        parts.append(", ".join(c.phones))
    if c.url:
        parts.append(c.url)
    if c.email:
        parts.append(c.email)
    return "• " + " — ".join(parts)


def build_reply(
    verdict: Verdict,
    *,
    directory: tuple[Contact, ...],
    is_media: bool = False,
) -> str:
    t = load_templates(_TEMPLATE_LANG.get(verdict.language, "en") if verdict.language else "en")
    lines: list[str] = []

    if verdict.source == VerdictSource.RULES_ONLY:
        lines.append(t["basic_check_label"])
    if is_media and verdict.transcript:
        lines.append(t["transcript_echo"].format(transcript=verdict.transcript))

    if verdict.risk == Risk.CRITICAL:
        lines.append(t["verdict_critical"])
    elif verdict.uncertain and verdict.risk.rank < Risk.HIGH.rank:
        lines.append(t["verdict_uncertain"])
    elif verdict.risk == Risk.HIGH:
        lines.append(t["verdict_high"])
    elif verdict.risk == Risk.MEDIUM:
        lines.append(t["verdict_medium"])
    else:
        lines.append(t["verdict_low"])

    if verdict.bank_first:
        bank = next((c for c in directory if c.id == "bank"), None)
        bank_note = bank.note if bank and bank.note else ""
        lines.append(t["bank_first"].format(bank_note=bank_note))

    flags = verdict.red_flags[:MAX_RED_FLAGS_SHOWN]
    if flags and verdict.risk != Risk.LOW:
        lines.append(t["red_flags_heading"])
        lines.extend(f"• {f.flag}" for f in flags)

    if verdict.risk == Risk.CRITICAL or verdict.bank_first:
        # CBSL is an escalation for later (bank did not resolve it), not an emergency step.
        # TODO: route by scam type (hijack/phishing -> CERT first, money lost -> CID first).
        report_to = [c for c in directory if c.id != "bank" and "bank_unresolved" not in c.purposes]
        if report_to:
            lines.append(t["report_heading"])
            lines.extend(_contact_line(c) for c in report_to)
        lines.append(t["offer_report"])
    elif verdict.risk == Risk.HIGH:
        lines.append(t["offer_report"])
    elif verdict.risk == Risk.MEDIUM or verdict.uncertain:
        lines.append(t["verify_steps"])

    lines.append(t["universal_rule"])
    return "\n\n".join(lines)
