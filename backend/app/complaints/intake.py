"""The complaint helper (spec 007 research R1, FR-008..FR-014, FR-021).

Code runs the conversation: it picks the next empty required field, in form order, and the
question text comes from reviewed templates. Gemini only reads the user's masked answer and
proposes values for the open fields. Code keeps a proposal only when:
- its quote is in the answer;
- its value passes validation;
- for amounts, card digits and text, its value is backed by the quote.

A kept proposal stays *pending* until the user confirms, changes or skips it. A field the
user did not give stays empty.

If Gemini fails, times out or is not configured, the complaint switches to the basic form for
good (research R6). The answer is still kept in the narrative.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

from app.complaints.data import load_complaint_fields, load_institutions
from app.complaints.fields import FieldError, FieldValue, required_fields, validate
from app.complaints.gemini import ExtractedValue, ExtractInput, Extractor, OpenField
from app.pipeline.redact import redact
from app.schemas import ScamType

log = logging.getLogger(__name__)

MAX_QUESTIONS = 10
MAX_ANSWER = 1000
RELATIVE_DATE_DAYS = 7
PREFILL_KEYS = ("scam_type", "origin", "received_at", "message", "links")

# Hints for Gemini about each field (English; never shown to the user).
_HINTS: dict[str, str] = {
    "amount_lost": "money the user lost or sent, in Sri Lankan rupees, as a whole number",
    "date_lost": "the date the money was taken or sent, as YYYY-MM-DD",
    "payment_method": "how the money was paid or taken",
    "bank": "the user's bank, as one of the option codes, or other:<name>",
    "card_last4": "the last 4 digits of the user's card or account, only if the user wrote them",
    "transaction_ref": "a transaction reference number the user quotes",
    "insurer": "the insurance company named, as one of the option codes, or other:<name>",
    "policy_number": "the policy number the user quotes",
    "agent_contact": "the name or phone number the fake agent used",
    "account_hijacked": "which of the user's accounts was taken over",
}

Mode = Literal["helper", "form"]


@dataclass
class Form:
    """The complaint's form state; stored in the complaints row (data-model.md)."""

    scam_type: ScamType | None
    lang: str
    departments: list[str]
    followups: dict[str, bool]
    # key -> {"value": v, "by": "prefill" | "user" | "helper"} or {"skipped": True}
    fields: dict[str, dict[str, Any]] = field(default_factory=dict[str, dict[str, Any]])
    # key -> {"value": v, "quote": q}: proposals waiting for Yes / Change / Skip
    pending: dict[str, dict[str, Any]] = field(default_factory=dict[str, dict[str, Any]])
    questions_asked: int = 0
    narrative: str = ""
    mode: Mode = "helper"


def required(form: Form) -> list[str]:
    return required_fields(form.departments, form.followups)


def _settled(form: Form, key: str) -> bool:
    return key in form.fields


def confirmed_values(form: Form) -> dict[str, FieldValue]:
    """Confirmed, non-skipped values, prefill included."""
    return {k: v["value"] for k, v in form.fields.items() if "value" in v}


def next_question(form: Form) -> str | None:
    """The next required field to ask about, or None (form mode, done, or 10 questions)."""
    if form.mode == "form" or form.questions_asked >= MAX_QUESTIONS:
        return None
    for key in required(form):
        if not _settled(form, key) and key not in form.pending:
            return key
    return None


def ready_for_review(form: Form) -> bool:
    if form.questions_asked >= MAX_QUESTIONS:
        return True
    return all(_settled(form, key) for key in required(form))


# --- User actions ----------------------------------------------------------------------------


def confirm(form: Form, key: str) -> None:
    proposal = form.pending.pop(key)  # KeyError when nothing is pending for this field
    form.fields[key] = {"value": proposal["value"], "by": "helper"}


def change(form: Form, key: str, raw: object, *, today: date) -> None:
    value = validate(key, raw, today=today)
    form.pending.pop(key, None)
    form.fields[key] = {"value": value, "by": "user"}


def skip(form: Form, key: str) -> None:
    if key not in load_complaint_fields().fields:
        raise FieldError(key, "unknown_field")
    form.pending.pop(key, None)
    form.fields[key] = {"skipped": True}


def set_values(form: Form, values: Mapping[str, object], *, today: date) -> None:
    """The whole-form view and the basic form: every value is validated first, then saved."""
    clean = {key: validate(key, raw, today=today) for key, raw in values.items()}
    for key, value in clean.items():
        form.pending.pop(key, None)
        form.fields[key] = {"value": value, "by": "user"}


# --- One helper turn -------------------------------------------------------------------------


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


def _backed_by_quote(kind: str, value: FieldValue, quote: str) -> bool:
    """For kinds that copy what the user wrote, the value must come from the quote."""
    if kind == "amount":
        return str(value) in re.sub(r"\D", "", quote)
    if kind == "last4":
        return str(value) in quote
    if kind == "text":
        return _norm(str(value)) in _norm(redact(quote).text)
    return True


def _accept(
    candidate: ExtractedValue, open_keys: set[str], answer_masked: str, today: date
) -> FieldValue | None:
    key = candidate.field
    if key not in open_keys:
        return None
    if not candidate.quote.strip() or _norm(candidate.quote) not in _norm(answer_masked):
        return None
    try:
        value = validate(key, candidate.value, today=today)
    except FieldError:
        return None
    kind = load_complaint_fields().fields[key].kind
    if not _backed_by_quote(kind, value, candidate.quote):
        return None
    # A relative date ("last night", no digits in the quote): only within the last week.
    relative = kind == "date" and not re.search(r"\d", candidate.quote)
    if relative and date.fromisoformat(str(value)) < today - timedelta(days=RELATIVE_DATE_DAYS):
        return None
    return value


def _institutions(kind: str) -> dict[str, str]:
    inst = load_institutions()
    rows = inst.banks if kind == "bank" else inst.insurers if kind == "insurer" else ()
    return {i.code: i.name for i in rows}


def _codes(key: str, spec: Mapping[str, Any]) -> tuple[str, ...]:
    """Option codes Gemini must answer with: choices, or the bank and insurer codes."""
    kind = spec[key].kind
    if kind in ("bank", "insurer"):
        return tuple(_institutions(kind))
    return tuple(spec[key].options)


def _hint(key: str, kind: str) -> str:
    hint = _HINTS.get(key, key)
    if kind in ("bank", "insurer"):
        names = "; ".join(f"{code} = {name}" for code, name in _institutions(kind).items())
        hint = f"{hint}. Codes: {names}"
    return hint


def _open_fields(form: Form, exclude: str | None) -> list[str]:
    spec = load_complaint_fields().fields
    return [
        key
        for key in required(form)
        if key != exclude
        and key != "what_happened"
        and not _settled(form, key)
        and key not in form.pending
        and key in spec
    ]


async def answer(
    form: Form,
    text: str,
    extractor: Extractor | None,
    *,
    timeout_s: float,
    today: date,
) -> Form:
    """Take one free-text answer: mask it, keep it, and let Gemini propose values."""
    masked = redact(text.strip()[:MAX_ANSWER]).text
    if not masked:
        return form
    form.narrative = f"{form.narrative}\n{masked}".strip()
    question = next_question(form)
    if question is not None:
        form.questions_asked += 1
        spec = load_complaint_fields().fields[question]
        if spec.kind == "text":
            # The answer to a text question is that field's value, in the user's own words.
            with contextlib.suppress(FieldError):
                form.fields[question] = {
                    "value": validate(question, masked, today=today),
                    "by": "user",
                }

    if form.mode == "form":
        return form
    if extractor is None:
        form.mode = "form"
        return form
    open_keys = _open_fields(form, exclude=None)
    if not open_keys:
        return form

    spec = load_complaint_fields().fields
    inp = ExtractInput(
        scam_type=form.scam_type.value if form.scam_type else "unknown",
        lang=form.lang,
        open_fields=tuple(
            OpenField(
                key=k, kind=spec[k].kind, hint=_hint(k, spec[k].kind), options=_codes(k, spec)
            )
            for k in open_keys
        ),
        today=today.isoformat(),
        answer_masked=masked,
    )
    try:
        result = await asyncio.wait_for(extractor.extract(inp), timeout=timeout_s)
    except Exception as e:  # timeout, quota, refusal, invalid output: all the same (R6)
        log.warning(
            "complaint extraction failed (%s); switching to the basic form", type(e).__name__
        )
        form.mode = "form"
        return form

    keys = set(open_keys)
    for candidate in result.values:
        value = _accept(candidate, keys, masked, today)
        if value is not None:
            form.pending[candidate.field] = {"value": value, "quote": candidate.quote}
            keys.discard(candidate.field)  # one proposal per field per answer
    return form
