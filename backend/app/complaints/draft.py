"""The complaint statement (spec 007 FR-017, FR-018; research R4).

- Gemini writes only the English statement, using {placeholders} for every fact. It never sees
  the values.
- The draft guard rejects a draft that:
  - has a digit Gemini wrote itself (ASCII, Sinhala or Tamil digits);
  - uses a placeholder that is not a confirmed field;
  - is too long.

  Code then fills the placeholders with the confirmed values, so no number, date, account or
  name can be invented.
- An answer the user confirmed but the draft did not use is listed under the draft, with its
  reviewed label, so the user reads everything they gave before approving.
- When the draft is rejected, or Gemini fails or is slow, the reviewed template statement is
  used.
- The statement in the user's language is always the reviewed template (constitution:
  Sinhala and Tamil text comes from reviewed templates).

The user approves the exact text; `draft_hash` is what the submit must match.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from dataclasses import dataclass
from typing import Literal

from app.complaints.data import load_complaint_fields
from app.complaints.fields import FieldValue, display
from app.complaints.gemini import Drafter, DraftInput
from app.complaints.intake import PREFILL_KEYS, Form, confirmed_values
from app.data import load_templates

log = logging.getLogger(__name__)

MAX_STATEMENT = 1200
_PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
_DIGIT = re.compile(r"[0-9෦-෯௦-௯]")


class DraftRejected(ValueError):
    pass


@dataclass(frozen=True)
class Statement:
    statement_en: str
    statement_local: str | None
    source: Literal["gemini", "template"]
    suggested_department: str | None
    draft_hash: str


def draft_hash(statement_en: str, statement_local: str | None) -> str:
    return hashlib.sha256(f"{statement_en}\n{statement_local or ''}".encode()).hexdigest()


def check_draft(text: str, placeholders: set[str]) -> None:
    """Raise DraftRejected unless the draft is safe to fill (contracts/gemini-schemas.md §2)."""
    if not text.strip():
        raise DraftRejected("empty")
    if len(text) > MAX_STATEMENT:
        raise DraftRejected("too long")
    for name in _PLACEHOLDER.findall(text):
        if name not in placeholders:
            raise DraftRejected(f"unknown placeholder {name}")
    if _DIGIT.search(_PLACEHOLDER.sub("", text)):
        raise DraftRejected("a digit outside a placeholder")


def fill(text: str, values: dict[str, str]) -> str:
    return _PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def _display_values(form: Form, lang: str) -> dict[str, str]:
    t = load_templates(lang)
    spec = load_complaint_fields().fields
    out: dict[str, str] = {}
    for key, value in confirmed_values(form).items():
        if key in PREFILL_KEYS:
            out[key] = str(value)
        elif spec[key].kind == "choice":
            out[key] = t.get(f"option.{key}.{value}", str(value))
        else:
            out[key] = display(key, value)
    return out


def template_statement(form: Form, lang: str) -> str:
    """The reviewed template statement in `lang`, holding only confirmed facts."""
    t = load_templates(lang)
    values = _display_values(form, lang)
    intro = {
        "received_at": values.get("received_at", ""),
        "origin": values.get("origin", ""),
        "type_name": values.get("scam_type", ""),
    }
    lines = [fill(t["statement.intro"], intro)]
    if "message" in values:
        lines.append(fill(t["statement.message"], values))
    acted = [
        t[f"statement.answer.{k}"]
        for k, yes in form.followups.items()
        if yes and f"statement.answer.{k}" in t
    ]
    lines.append(
        fill(t["statement.answers"], {"answers": "; ".join(acted) or t["statement.answer.none"]})
    )
    lines.extend(_details(t, values, used=set()))
    lines.append(t["statement.closing"])
    return "\n".join(lines)


def _details(t: dict[str, str], values: dict[str, str], *, used: set[str]) -> list[str]:
    """The "Details:" list of the user's confirmed answers, in form order, without `used`."""
    spec = load_complaint_fields().fields
    details = [
        f"- {t.get(f'label.{key}', key)}: {values[key]}"
        for key in sorted(
            (k for k in values if k in spec and k not in used), key=lambda k: spec[k].order
        )
    ]
    return [t["statement.details"], *details] if details else []


async def build_statement(form: Form, drafter: Drafter | None, *, timeout_s: float) -> Statement:
    values: dict[str, FieldValue] = confirmed_values(form)
    placeholders = set(values)
    en_values = _display_values(form, "en")
    statement_en: str | None = None
    suggested: str | None = None
    if drafter is not None and form.mode == "helper":
        inp = DraftInput(
            scam_type=form.scam_type.value if form.scam_type else "unknown",
            lang=form.lang,
            risk="",
            followups=dict(form.followups),
            placeholders=tuple(sorted(placeholders)),
            narrative_masked=form.narrative,
            departments=tuple(form.departments),
        )
        try:
            result = await asyncio.wait_for(drafter.draft(inp), timeout=timeout_s)
            check_draft(result.statement_en, placeholders)
            # The draft need not use every placeholder: list the answers it left out.
            left_out = _details(
                load_templates("en"), en_values, used=set(_PLACEHOLDER.findall(result.statement_en))
            )
            statement_en = "\n".join([fill(result.statement_en, en_values), *left_out])
            suggested = result.suggested_department
        except Exception as e:  # rejected, failed or slow: the template is always correct
            log.info("statement draft not used (%s); using the template", type(e).__name__)
            statement_en = None
    source: Literal["gemini", "template"] = "gemini" if statement_en is not None else "template"
    if statement_en is None:
        statement_en = template_statement(form, "en")
    local = None if form.lang == "en" else template_statement(form, form.lang)
    return Statement(
        statement_en=statement_en,
        statement_local=local,
        source=source,
        suggested_department=suggested,
        draft_hash=draft_hash(statement_en, local),
    )
