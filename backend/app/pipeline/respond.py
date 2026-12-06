"""Step 6: build the reply from pre-reviewed template blocks.

Rules this module guarantees (tests/test_respond.py):
- The reply is written entirely in `verdict.reply_language`: every block, including rule and
  enrichment warning signs (`flag.<key>`) and the bank note, comes from that language's
  templates. Only Gemini's own warning signs are model text, written in the message's language
  (for app checks, in the language the user chose in the app: spec 002 research R3).
- A rules-only verdict always carries the "Basic check (AI unavailable)" label.
- Contacts and phone numbers come only from the directory, never from the model.
- When the bank comes first, the bank step appears before any other contact.
- Every reply ends with the universal OTP / PIN / CVV rule.
- No reply ever says a message is "100% safe".

Block order: specs/001-telegram-text-check/contracts/telegram-bot.md, "Verdict reply structure".
"""

from __future__ import annotations

from dataclasses import dataclass

from app.complaints.data import load_followups
from app.complaints.routing import route
from app.data import Contact, load_templates
from app.pipeline.playbooks import PlaybookPart, build_playbook
from app.schemas import ReplyLanguage, Risk, ScamType, Verdict, VerdictFlag, VerdictSource

MAX_RED_FLAGS_SHOWN = 3
BLOCK_SEP = "\n\n"  # between reply blocks in the one-text reply

NOTICE_KEYS = ("off_topic", "slow_down")


def _contact_line(c: Contact) -> str:
    parts = [c.org]
    if c.phones:
        parts.append(", ".join(c.phones))
    if c.url:
        parts.append(c.url)
    if c.email:
        parts.append(c.email)
    return "• " + " — ".join(parts)


def build_notice(key: str, lang: ReplyLanguage) -> str:
    """A fixed message that is not a verdict (off topic, slow down)."""
    if key not in NOTICE_KEYS:
        raise ValueError(f"unknown notice {key!r}")
    return load_templates(lang)[key]


@dataclass(frozen=True)
class FlagPart:
    text: str  # in the reply language (template) or as Gemini wrote it
    evidence: str  # exact quote from the message


@dataclass(frozen=True)
class ReplyParts:
    """One verdict's reply, block by block (spec 002 research R4).

    `build_reply` joins these into one text (`/analyse`, the eval); the app API returns them so
    the app can lay them out. Both come from this one function, so the two never disagree.
    """

    universal_rule: str
    notice: str | None = None  # off-topic refusal; when set, only it and the rule are shown
    basic_label: str | None = None
    transcript: str | None = None
    headline: str | None = None
    type_label: str | None = None
    bank_step: str | None = None
    flags_heading: str | None = None
    flags: tuple[FlagPart, ...] = ()
    report_heading: str | None = None
    contacts: tuple[Contact, ...] = ()
    contact_lines: tuple[str, ...] = ()
    offer_report: bool = False
    offer_report_text: str = ""  # the text reply's wording ("Reply YES"); the app shows a button
    # Spec 007 FR-003: one-tap questions on a High verdict, as (key, text).
    followups: tuple[tuple[str, str], ...] = ()
    # Spec 007 FR-002 / FR-006: what to do for this scam type, and who to report to (code, name).
    todo: str | None = None
    report_to: tuple[tuple[str, str], ...] = ()
    advice: str | None = None
    # What to do once the user says they acted, by what they did (pipeline/playbooks.py). The app
    # shows it; the text reply does not. None when the scam type or the language has no playbook.
    playbook: PlaybookPart | None = None


def _flag_text(t: dict[str, str], f: VerdictFlag) -> str:
    return t[f"flag.{f.key}"].format(**f.params) if f.key else f.flag


def build_reply_parts(
    verdict: Verdict,
    *,
    directory: tuple[Contact, ...],
    is_media: bool = False,
    message_text: str | None = None,
) -> ReplyParts:
    """`message_text` is the redacted message itself, when the caller has it: the playbook reads
    it, not the model's transcript, to see which account the message is about."""
    t = load_templates(verdict.reply_language)

    if verdict.off_topic:
        return ReplyParts(universal_rule=t["universal_rule"], notice=t["off_topic"])

    if verdict.risk == Risk.CRITICAL:
        headline = t["verdict_critical"]
    elif verdict.uncertain and verdict.risk.rank < Risk.HIGH.rank:
        headline = t["verdict_uncertain"]
    elif verdict.risk == Risk.HIGH:
        headline = t["verdict_high"]
    elif verdict.risk == Risk.MEDIUM:
        headline = t["verdict_medium"]
    else:
        headline = t["verdict_low"]

    flags = verdict.red_flags[:MAX_RED_FLAGS_SHOWN] if verdict.risk != Risk.LOW else []

    contacts: tuple[Contact, ...] = ()
    offer_report = False
    advice: str | None = None
    if verdict.risk == Risk.CRITICAL or verdict.bank_first:
        # CBSL is an escalation for later (bank did not resolve it), not an emergency step.
        # TODO: route by scam type (hijack/phishing -> CERT first, money lost -> CID first).
        contacts = tuple(
            c for c in directory if c.id != "bank" and "bank_unresolved" not in c.purposes
        )
        offer_report = True
    elif verdict.risk == Risk.HIGH:
        offer_report = True
    elif verdict.risk == Risk.MEDIUM or verdict.uncertain:
        advice = t["verify_steps"]

    followups: tuple[tuple[str, str], ...] = ()
    if verdict.risk == Risk.HIGH and verdict.scam_type is not None:
        keys = load_followups().by_type.get(verdict.scam_type.value, ())
        followups = tuple((k, t[f"followup.{k}"]) for k in keys)

    todo: str | None = None
    report_to: tuple[tuple[str, str], ...] = ()
    if verdict.scam_type is not None and verdict.scam_type != ScamType.OK:
        todo = t.get(f"todo.{verdict.scam_type.value}")
        if verdict.risk in (Risk.HIGH, Risk.CRITICAL):
            report_to = tuple((code, t[f"dept.{code}"]) for code in route(verdict.scam_type, {}))

    playbook: PlaybookPart | None = None
    if verdict.scam_type is not None and verdict.risk != Risk.LOW:
        text = message_text if message_text is not None else verdict.transcript
        playbook = build_playbook(verdict.scam_type, text, verdict.reply_language)

    return ReplyParts(
        playbook=playbook,
        followups=followups,
        todo=todo,
        report_to=report_to,
        universal_rule=t["universal_rule"],
        basic_label=t["basic_check_label"] if verdict.source == VerdictSource.RULES_ONLY else None,
        transcript=(
            t["transcript_echo"].format(transcript=verdict.transcript)
            if is_media and verdict.transcript
            else None
        ),
        headline=headline,
        type_label=t[f"type.{verdict.scam_type.value}" if verdict.scam_type else "type.unknown"],
        bank_step=t["bank_first"].format(bank_note=t["bank_note"]) if verdict.bank_first else None,
        flags_heading=t["red_flags_heading"] if flags else None,
        flags=tuple(FlagPart(text=_flag_text(t, f), evidence=f.evidence) for f in flags),
        report_heading=t["report_heading"] if contacts else None,
        contacts=contacts,
        contact_lines=tuple(_contact_line(c) for c in contacts),
        offer_report=offer_report,
        offer_report_text=t["offer_report"],
        advice=advice,
    )


def build_reply(
    verdict: Verdict,
    *,
    directory: tuple[Contact, ...],
    is_media: bool = False,
) -> str:
    p = build_reply_parts(verdict, directory=directory, is_media=is_media)
    if p.notice is not None:
        return BLOCK_SEP.join([p.notice, p.universal_rule])

    lines = [x for x in (p.basic_label, p.transcript, p.headline, p.type_label, p.bank_step) if x]
    if p.flags_heading:
        lines.append(p.flags_heading)
        lines.extend(f"• {f.text}" for f in p.flags)
    if p.report_heading:
        lines.append(p.report_heading)
        lines.extend(p.contact_lines)
    if p.offer_report:
        lines.append(p.offer_report_text)
    if p.advice:
        lines.append(p.advice)
    lines.append(p.universal_rule)
    return BLOCK_SEP.join(lines)
