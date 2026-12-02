"""Drafting the complaint statement (spec 007 FR-017, FR-018; research R4).

Gemini writes only the English statement, with {placeholders} for facts. The guard rejects any
digit it wrote itself and any unknown placeholder, and the template is used instead. The
user's-language statement is always the reviewed template.
"""

from __future__ import annotations

import hashlib

import pytest

from app.complaints.draft import (
    DraftRejected,
    build_statement,
    check_draft,
    draft_hash,
    fill,
    template_statement,
)
from app.complaints.intake import Form
from app.schemas import ScamType
from tests.fakes_complaints import FakeComplaints


def form(lang: str = "en") -> Form:
    return Form(
        scam_type=ScamType.BNK,
        lang=lang,
        departments=["BANK", "CYBER", "POLICE"],
        followups={"opened_link": True, "shared_code": True, "sent_money": True},
        fields={
            "scam_type": {"value": "fake bank message or link (phishing)", "by": "prefill"},
            "origin": {"value": "SMS", "by": "prefill"},
            "received_at": {"value": "30 Nov 2026", "by": "prefill"},
            "message": {"value": "BOC: verify at http://boc-verify-lk.top", "by": "prefill"},
            "what_happened": {"value": "they took my money", "by": "user"},
            "amount_lost": {"value": 25000, "by": "helper"},
            "bank": {"value": "BOC", "by": "user"},
            "transaction_ref": {"skipped": True},
        },
    )


PLACEHOLDERS = {"amount_lost", "bank", "received_at"}


@pytest.mark.parametrize(
    "text",
    [
        "I lost 25000 rupees",
        "I lost {amount_lost} on day ෧",  # Sinhala lith digit
        "I lost {amount_lost} on day ௧",  # Tamil digit
        "My NIC is {nic}",
        "x" * 1201,
    ],
)
def test_the_guard_rejects(text: str) -> None:
    with pytest.raises(DraftRejected):
        check_draft(text, PLACEHOLDERS)


def test_the_guard_accepts_placeholders_only() -> None:
    check_draft("On {received_at} I lost {amount_lost} from my {bank} account.", PLACEHOLDERS)


def test_fill_uses_display_values() -> None:
    assert fill(
        "{amount_lost} at {bank}", {"amount_lost": "LKR 25,000", "bank": "Bank of Ceylon"}
    ) == ("LKR 25,000 at Bank of Ceylon")


async def test_a_good_draft_is_filled_with_confirmed_values() -> None:
    ai = FakeComplaints(
        statement_en="On {received_at} I lost {amount_lost} from my {bank} account."
    )
    s = await build_statement(form(), ai, timeout_s=1)
    assert s.source == "gemini"
    assert s.statement_en == "On 30 Nov 2026 I lost LKR 25,000 from my Bank of Ceylon account."
    assert s.statement_local is None, "English users read the English statement"


async def test_only_confirmed_non_empty_fields_are_placeholders_and_values_are_not_sent() -> None:
    ai = FakeComplaints(statement_en="I lost {amount_lost}.")
    await build_statement(form(), ai, timeout_s=1)
    request = ai.requests[0]
    assert "amount_lost" in request and "bank" in request
    assert "transaction_ref" not in request, "a skipped field is not a placeholder"
    assert "25000" not in request and "25,000" not in request, "values never reach Gemini"


@pytest.mark.parametrize(
    "ai",
    [
        FakeComplaints(statement_en="I lost 25000 rupees."),
        FakeComplaints(statement_en="My card {card_last4} was used."),
        FakeComplaints(fail={"draft"}),
        FakeComplaints(delay=2),
    ],
    ids=["digit", "unknown-placeholder", "failure", "timeout"],
)
async def test_a_rejected_or_failed_draft_falls_back_to_the_template(ai: FakeComplaints) -> None:
    f = form()
    s = await build_statement(f, ai, timeout_s=0.2)
    assert s.source == "template"
    assert s.statement_en == template_statement(f, "en")


async def test_no_ai_uses_the_template() -> None:
    f = form()
    s = await build_statement(f, None, timeout_s=1)
    assert s.source == "template"
    assert s.statement_en == template_statement(f, "en")


async def test_the_local_statement_is_always_the_template() -> None:
    f = form(lang="si")
    ai = FakeComplaints(statement_en="I lost {amount_lost}.")
    s = await build_statement(f, ai, timeout_s=1)
    assert s.statement_local == template_statement(f, "si")
    assert s.statement_local != "I lost LKR 25,000."


def test_the_template_holds_only_confirmed_facts() -> None:
    text = template_statement(form(), "en")
    assert "LKR 25,000" in text and "Bank of Ceylon" in text
    assert "Transaction reference" not in text, "skipped fields are left out"
    assert "they took my money" in text


async def test_suggested_department_is_passed_through() -> None:
    ai = FakeComplaints(statement_en="I lost {amount_lost}.", suggested_department="INS")
    s = await build_statement(form(), ai, timeout_s=1)
    assert s.suggested_department == "INS"


async def test_hash_covers_both_statements() -> None:
    f = form(lang="si")
    s = await build_statement(f, FakeComplaints(statement_en="I lost {amount_lost}."), timeout_s=1)
    expected = hashlib.sha256(f"{s.statement_en}\n{s.statement_local}".encode()).hexdigest()
    assert s.draft_hash == expected == draft_hash(s.statement_en, s.statement_local)
    assert draft_hash("a", None) == hashlib.sha256(b"a\n").hexdigest()
