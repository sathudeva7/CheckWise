"""The on-device filter (spec 003 FR-001–FR-003; research R3).

The phone runs the same filter from `mobile/src/filter/patterns.ts`, which is exported from
these patterns; the last test fails when that file is out of date.
"""

import json
from pathlib import Path

import pytest

from app.pipeline.device_filter import filter_hits, filter_patterns, needs_check
from app.pipeline.rules import run_rules

ROOT = Path(__file__).resolve().parents[2]
EXPORTED = ROOT / "mobile" / "src" / "filter" / "patterns.ts"

SCAMS = [
    "Dear BOC customer, your account will be suspended. Verify at http://boc-verify-lk.top",
    "Please send me the 6-digit code you just got to join the Zoom meeting",
    "Download the wedding invitation: invite_card.apk",
    "Call 077 123 4567 now to claim your prize",
    "Pay Rs 5,000 customs fee to release your parcel",
    "This is CID officer. Your account is linked to money laundering, pay the fine today",
    "URGENT: your card is blocked",
    "Machan, oyata dan awa 6-digit code eka mata ewanna, Zoom meeting ekata join wenna",
    "ඔබගේ ගිණුම අත්හිටුවා ඇත. වහාම http://boc-lk.info වෙත යන්න",
    "உங்கள் கணக்கு முடக்கப்பட்டுள்ளது. 0771234567 அழைக்கவும்",
    "Enter your OTP at this page",
    "Visit boc-secure-login.top to keep your account",
]

ORDINARY = [
    "See you at 7 for dinner",
    "Amma called, please call her back",
    "Happy birthday! Have a great day",
    "Are you coming to the wedding on Sunday?",
    "ඔයා කොහෙද ඉන්නේ? මම ගෙදර යනවා",
    "நாளை சந்திப்போம், சாப்பிட்டீர்களா?",
    "Thanks, I got it",
    "Can you buy bread on the way home",
]


# Genuine bank messages that warn the customer not to share a code (made-up details).
BANK_WARNINGS = [
    "LKR 7,500.00 debited to Ac No:12345XXXXX67 on 07/12/26 Reason:MB BillPmt Bal:LKR 18,005.98 "
    "Protect from scams DO NOT SHARE ACCOUNT DETAILS /OTP",
    "Your OTP is 482913. Do not share it with anyone.",
    "HNB: Never share your OTP or PIN with anyone. Our staff will never ask for it.",
]


def _rule_ids(text: str) -> set[str]:
    return {h.removeprefix("rule.") for h in filter_hits(text) if h.startswith("rule.")}


@pytest.mark.parametrize("text", BANK_WARNINGS)
def test_do_not_share_warning_is_not_a_credential_request(text: str) -> None:
    """A full-rule hit makes the phone alert at once, so the server's exception must apply."""
    assert "rule.credential_request" not in filter_hits(text)
    assert needs_check(text), "still sent for a check: the filter never keeps back more"


@pytest.mark.parametrize("text", [*SCAMS, *ORDINARY, *BANK_WARNINGS])
def test_rule_hits_are_the_servers_rule_hits(text: str) -> None:
    """The phone says a rule fired exactly when the server's own rule does."""
    assert _rule_ids(text) == {h.rule_id for h in run_rules(text)}


@pytest.mark.parametrize("text", SCAMS)
def test_scams_are_passed_on(text: str) -> None:
    assert needs_check(text), text


@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_messages_are_kept_back(text: str) -> None:
    assert not needs_check(text), (text, filter_hits(text))


def test_hit_ids_name_their_source() -> None:
    ids = {p.id for p in filter_patterns()}
    assert ids, "no patterns"
    assert all(i.split(".")[0] in {"extract", "rule", "word", "redact"} for i in ids)
    assert "extract.url" in ids and "rule.meeting_code" in ids
    assert "extract.url" in filter_hits("Pay at http://x.top")
    assert filter_hits("See you at 7") == []


def test_ids_fit_the_device_hits_contract() -> None:
    ids = [p.id for p in filter_patterns()]
    assert len(ids) == len(set(ids))
    assert all(len(i) <= 64 for i in ids)
    assert len(filter_hits(" ".join(SCAMS))) <= 20


def test_exported_patterns_are_up_to_date() -> None:
    from scripts.export_mobile_patterns import build_export

    assert EXPORTED.exists(), "run: uv run python scripts/export_mobile_patterns.py"
    from scripts.export_mobile_patterns import HEADER

    text = EXPORTED.read_text(encoding="utf-8")
    assert text.startswith(HEADER) and text.endswith(";\n")
    on_disk = json.loads(text[len(HEADER) : -2])
    assert on_disk == build_export(), "run: uv run python scripts/export_mobile_patterns.py"
