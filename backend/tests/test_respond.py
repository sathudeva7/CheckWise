import re

import pytest

from app.data import load_directory, load_templates
from app.pipeline.enrich import Enrichment
from app.pipeline.extract import extract
from app.pipeline.guard import apply_guard
from app.pipeline.respond import build_reply
from app.pipeline.rules import run_rules
from app.schemas import Verdict, VerdictSource
from tests.factories import gemini

DIRECTORY = load_directory(require_verified=False)
UNIVERSAL = "no bank, police officer or CBSL will ever ask for your OTP, PIN or CVV"
MEETING = "Hi, please send me the 6-digit code to join the Zoom meeting."
_PHONE_LIKE = re.compile(r"\+?\d[\d\s-]{1,}\d")


def verdict(text: str, model=None, prior: bool = False) -> Verdict:
    return apply_guard(
        model,
        source_text=text,
        facts=extract(text),
        rule_hits=run_rules(text),
        enrichment=Enrichment(),
        prior_user_acted=prior,
    )


CASES = {
    "low": verdict("See you at 7", gemini(transcript="See you at 7")),
    "medium": verdict("Urgent: reply", gemini(transcript="Urgent: reply", risk="Medium")),
    "high": verdict(MEETING, gemini(transcript=MEETING, scam_type="OTP", risk="High")),
    "critical": verdict(
        MEETING, gemini(transcript=MEETING, scam_type="OTP", risk="High"), prior=True
    ),
    "rules_only": verdict(MEETING),
    "rules_only_nothing": verdict("Is this real?"),
}


@pytest.mark.parametrize("name", CASES)
def test_every_reply_ends_with_universal_rule(name: str) -> None:
    reply = build_reply(CASES[name], directory=DIRECTORY)
    assert reply.rstrip().endswith(UNIVERSAL + ".")


@pytest.mark.parametrize("name", CASES)
def test_never_claims_100_percent_safe(name: str) -> None:
    assert "100% safe" not in build_reply(CASES[name], directory=DIRECTORY).lower()


@pytest.mark.parametrize("name", CASES)
def test_phone_numbers_only_from_directory(name: str) -> None:
    allowed = {re.sub(r"\D", "", p) for c in DIRECTORY for p in c.phones}
    reply = build_reply(CASES[name], directory=DIRECTORY)
    for number in _PHONE_LIKE.findall(reply):
        assert re.sub(r"\D", "", number) in allowed, f"number not from directory: {number}"


def test_rules_only_reply_is_labelled() -> None:
    for name in ("rules_only", "rules_only_nothing"):
        assert "Basic check (AI unavailable)" in build_reply(CASES[name], directory=DIRECTORY)
    assert "Basic check" not in build_reply(CASES["high"], directory=DIRECTORY)


def test_critical_reply_puts_bank_before_other_contacts() -> None:
    reply = build_reply(CASES["critical"], directory=DIRECTORY)
    bank = reply.index("call your bank")
    assert bank < reply.index("Sri Lanka CERT")
    assert bank < reply.index("CID")
    assert "CBSL Financial Consumer" not in reply  # escalation only, not an emergency step


def test_uncertain_reply_says_not_sure() -> None:
    assert "not sure" in build_reply(CASES["rules_only_nothing"], directory=DIRECTORY)


def test_media_echoes_transcript() -> None:
    reply = build_reply(CASES["high"], directory=DIRECTORY, is_media=True)
    assert reply.count("I heard:") == 1


# --- spec 001: structure and language (contracts/telegram-bot.md "Verdict reply structure") ---

import json  # noqa: E402
from pathlib import Path  # noqa: E402

from app.pipeline import respond as respond_module  # noqa: E402
from app.pipeline.enrich import Enrichment as _Enrichment  # noqa: E402

EN_TEMPLATES = json.loads(
    (Path(respond_module.__file__).resolve().parents[1] / "data/templates/en.json").read_text()
)


class _Markers(dict):
    """Template set where every block renders as [lang:key]."""

    def __init__(self, lang: str) -> None:
        super().__init__()
        self.lang = lang

    def __missing__(self, key: str) -> str:
        return f"[{self.lang}:{key}]"


@pytest.fixture
def markers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(respond_module, "load_templates", lambda lang: _Markers(lang))


def blocks(reply: str) -> list[str]:
    return reply.split("\n\n")


def test_type_line_follows_verdict_line(markers: None) -> None:
    b = blocks(build_reply(CASES["high"], directory=DIRECTORY))
    assert b[0] == "[en:verdict_high]"
    assert b[1] == "[en:type.OTP]"
    b = blocks(build_reply(CASES["rules_only_nothing"], directory=DIRECTORY))
    assert b[0] == "[en:basic_check_label]"
    assert b[2] == "[en:type.unknown]"


def test_off_topic_reply_is_only_refusal_and_rule(markers: None) -> None:
    text = "What's the weather tomorrow?"
    v = verdict(text, gemini(transcript=text, is_received_message=False))
    assert build_reply(v, directory=DIRECTORY) == "[en:off_topic]\n\n[en:universal_rule]"


def test_templates_follow_reply_language(markers: None) -> None:
    sinhala = "ඔබගේ ගිණුම අත්හිටුවා ඇත. වහාම සබැඳිය ඔබන්න."
    reply = build_reply(verdict(sinhala), directory=DIRECTORY)
    assert "[si:verdict_" in reply
    assert "[en:" not in reply


def test_critical_block_order(markers: None) -> None:
    reply = build_reply(CASES["critical"], directory=DIRECTORY)
    order = [
        "[en:verdict_critical]",
        "[en:type.OTP]",
        "[en:bank_first]",
        "[en:red_flags_heading]",
        "[en:report_heading]",
        "[en:offer_report]",
        "[en:universal_rule]",
    ]
    positions = [reply.index(k) for k in order]
    assert positions == sorted(positions)


# --- spec 001, analyze C1: no English from code or directory in a Sinhala reply ---

SINHALA_SCAM = "කරුණාකර Zoom meeting එකට join වෙන්න ඔබට ලැබුණු code එක මට ඉක්මනින් එවන්න"


def test_sinhala_reply_has_no_english_rule_flag_or_directory_note(markers: None) -> None:
    model = gemini(
        transcript=SINHALA_SCAM, language="si", scam_type="OTP", risk="High", user_acted=True
    )
    v = apply_guard(
        model,
        source_text=SINHALA_SCAM,
        facts=extract(SINHALA_SCAM),
        rule_hits=run_rules(SINHALA_SCAM),
        enrichment=_Enrichment(lookalike_domains={"boc-lk-verify.top": "boc.lk"}),
    )
    assert v.reply_language == "si"
    assert v.bank_first
    assert any(f.origin == "rule" for f in v.red_flags)
    assert any(f.origin == "enrichment" for f in v.red_flags)
    reply = build_reply(v, directory=DIRECTORY)
    english_flags = [val for key, val in EN_TEMPLATES.items() if key.startswith("flag.")]
    notes = [c.note for c in DIRECTORY if c.note]
    for text in english_flags + notes:
        assert text.split("{")[0] not in reply, f"English text leaked: {text!r}"
    assert "[si:flag.meeting_code]" in reply
    assert "[si:flag.lookalike_domain]" in reply


# --- US2: basic checks reply in the message's script (T038, research R6) ---


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("ඔබගේ ගිණුම අත්හිටුවා ඇත. Zoom meeting code එක එවන්න", "si"),
        ("உங்கள் கணக்கு முடக்கப்பட்டுள்ளது. Zoom meeting code அனுப்பவும்", "ta"),
    ],
)
def test_rules_only_reply_uses_script_language(markers: None, text: str, lang: str) -> None:
    v = verdict(text)
    assert v.source == VerdictSource.RULES_ONLY
    reply = build_reply(v, directory=DIRECTORY)
    assert reply.startswith(f"[{lang}:basic_check_label]")
    assert f"[{'en' if lang != 'en' else 'si'}:" not in reply


# --- spec 002: structured reply parts for the app (research R4, contracts/app-api.md) ---

from app.pipeline.respond import ReplyParts, build_reply_parts  # noqa: E402

PART_CASES = {
    **CASES,
    "off_topic": verdict(
        "What's the weather tomorrow?",
        gemini(transcript="What's the weather tomorrow?", is_received_message=False),
    ),
    "uncertain_medium": verdict("Click http://example.top now", gemini(risk="Low")),
}


def _joined(p: ReplyParts) -> str:
    """How the bot joins the parts (the reply build_reply sends)."""
    if p.notice is not None:
        return "\n\n".join([p.notice, p.universal_rule])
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
    return "\n\n".join(lines)


@pytest.mark.parametrize("name", PART_CASES)
def test_parts_join_to_the_bot_reply(name: str) -> None:
    v = PART_CASES[name]
    parts = build_reply_parts(v, directory=DIRECTORY)
    assert _joined(parts) == build_reply(v, directory=DIRECTORY)


@pytest.mark.parametrize("name", PART_CASES)
def test_parts_media_transcript_matches_bot(name: str) -> None:
    v = PART_CASES[name]
    parts = build_reply_parts(v, directory=DIRECTORY, is_media=True)
    assert _joined(parts) == build_reply(v, directory=DIRECTORY, is_media=True)


def test_parts_offer_report_is_a_flag_not_reply_yes_text() -> None:
    parts = build_reply_parts(CASES["high"], directory=DIRECTORY)
    assert parts.offer_report is True
    fields = [parts.headline, parts.advice, parts.bank_step, parts.universal_rule]
    assert all("Reply YES" not in (f or "") for f in fields)
    assert build_reply_parts(CASES["low"], directory=DIRECTORY).offer_report is False


def test_parts_rules_only_has_label_and_gemini_has_none() -> None:
    assert build_reply_parts(CASES["rules_only"], directory=DIRECTORY).basic_label
    assert build_reply_parts(CASES["high"], directory=DIRECTORY).basic_label is None


def test_parts_contacts_only_from_directory_and_bank_step_first() -> None:
    parts = build_reply_parts(CASES["critical"], directory=DIRECTORY)
    assert parts.bank_step is not None
    assert parts.contacts and all(c in DIRECTORY for c in parts.contacts)
    assert all(c.id != "bank" for c in parts.contacts)


def test_parts_low_has_no_flags_and_off_topic_only_notice() -> None:
    low = build_reply_parts(CASES["low"], directory=DIRECTORY)
    assert low.flags == () and low.flags_heading is None
    off = build_reply_parts(PART_CASES["off_topic"], directory=DIRECTORY)
    assert off.notice is not None
    assert off.headline is None and off.flags == () and off.type_label is None


def test_parts_flags_keep_evidence_quotes() -> None:
    parts = build_reply_parts(CASES["high"], directory=DIRECTORY)
    assert parts.flags
    for f in parts.flags:
        assert f.evidence and f.evidence in MEETING
    assert len(parts.flags) <= 3


# --- What to do after the user acted (pipeline/playbooks.py) ---


def test_parts_carry_a_playbook_for_a_covered_scam_type_and_the_bot_reply_does_not() -> None:
    parts = build_reply_parts(CASES["high"], directory=DIRECTORY)
    assert parts.playbook is not None and parts.playbook.plans
    step = parts.playbook.plans[0].steps[0]
    assert step.title not in build_reply(CASES["high"], directory=DIRECTORY)
    assert build_reply_parts(CASES["critical"], directory=DIRECTORY).playbook is not None


@pytest.mark.parametrize("name", ["low", "off_topic", "rules_only_nothing"])
def test_parts_have_no_playbook_without_a_covered_scam(name: str) -> None:
    assert build_reply_parts(PART_CASES[name], directory=DIRECTORY).playbook is None


def test_parts_playbook_reads_the_message_itself_not_the_transcript() -> None:
    """The model's transcript may differ from the message; the account comes from the message."""

    def first_plan(message_text: str | None = None) -> list[str]:
        parts = build_reply_parts(CASES["high"], directory=DIRECTORY, message_text=message_text)
        assert parts.playbook is not None
        plan = next(p for p in parts.playbook.plans if p.when == ("shared_code",))
        return [s.key for s in plan.steps]

    assert "whatsapp_reregister" not in first_plan()
    assert "whatsapp_reregister" in first_plan(message_text="Send me the WhatsApp code")
    assert "whatsapp_reregister" not in first_plan(message_text=MEETING)


@pytest.mark.parametrize("lang", ["si", "ta"])
def test_parts_playbook_is_never_english_on_a_sinhala_or_tamil_reply(lang: str) -> None:
    v = CASES["high"].model_copy(update={"reply_language": lang})
    playbook = build_reply_parts(v, directory=DIRECTORY).playbook
    english = load_templates("en")
    if playbook is not None:
        for plan in playbook.plans:
            assert all(s.title != english[f"step.{s.key}.title"] for s in plan.steps)
