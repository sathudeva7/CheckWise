"""Step 6: build the reply from pre-reviewed template blocks.

Rules this module guarantees (tests/test_respond.py):
- The reply is written entirely in `verdict.reply_language`: every block, including rule and
  enrichment warning signs (`flag.<key>`) and the bank note, comes from that language's
  templates. Only Gemini's own warning signs are model text, written in the message's language.
- A rules-only verdict always carries the "Basic check (AI unavailable)" label.
- Contacts and phone numbers come only from the directory, never from the model.
- When the bank comes first, the bank step appears before any other contact.
- Every reply ends with the universal OTP / PIN / CVV rule.
- No reply ever says a message is "100% safe".

Block order: contracts/telegram-bot.md, "Verdict reply structure".
"""

from __future__ import annotations

from app.data import Contact, load_templates
from app.schemas import ReplyLanguage, Risk, Verdict, VerdictFlag, VerdictSource

MAX_RED_FLAGS_SHOWN = 3

NOTICE_KEYS = ("welcome", "text_only", "off_topic", "slow_down", "group_redirect")


def _contact_line(c: Contact) -> str:
    parts = [c.org]
    if c.phones:
        parts.append(", ".join(c.phones))
    if c.url:
        parts.append(c.url)
    if c.email:
        parts.append(c.email)
    return "• " + " — ".join(parts)


def _flag_line(t: dict[str, str], f: VerdictFlag) -> str:
    text = t[f"flag.{f.key}"].format(**f.params) if f.key else f.flag
    return f"• {text}"


def build_notice(key: str, lang: ReplyLanguage) -> str:
    """A fixed message that is not a verdict (welcome, text only, slow down, ...)."""
    if key not in NOTICE_KEYS:
        raise ValueError(f"unknown notice {key!r}")
    return load_templates(lang)[key]


def build_reply(
    verdict: Verdict,
    *,
    directory: tuple[Contact, ...],
    is_media: bool = False,
) -> str:
    t = load_templates(verdict.reply_language)

    if verdict.off_topic:
        return "\n\n".join([t["off_topic"], t["universal_rule"]])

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

    lines.append(t[f"type.{verdict.scam_type.value}" if verdict.scam_type else "type.unknown"])

    if verdict.bank_first:
        lines.append(t["bank_first"].format(bank_note=t["bank_note"]))

    flags = verdict.red_flags[:MAX_RED_FLAGS_SHOWN]
    if flags and verdict.risk != Risk.LOW:
        lines.append(t["red_flags_heading"])
        lines.extend(_flag_line(t, f) for f in flags)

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
