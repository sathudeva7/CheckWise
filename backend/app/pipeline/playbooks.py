"""What to do next, once the user says they acted: steps by scam type and by what they did.

The steps are reviewed content (`app/data/playbooks.json`, wording in the templates). Code picks
them; the model never writes or orders a step. The only things read from the check are the scam
type and, for one variant, whether the message names WhatsApp.

Rules this module guarantees (tests/test_playbooks.py):
- When money or credentials are involved ("sent money", "shared a code"), the first step is the
  bank call, whatever the scam type (constitution IV).
- A plan never holds a phone number: the bank step opens the dialer for the number on the user's
  own card, and contacts stay in directory.json.
- The app gets one plan for every combination of "yes" answers, so it only looks a plan up and
  never joins steps itself.
- A language gets plans only when every step is in its own template file. Until then the app
  keeps its general screen in that language, never English steps on a Sinhala or Tamil screen.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.complaints.data import check_no_contacts, load_followups
from app.data import load_templates, template_keys
from app.schemas import ReplyLanguage, ScamType

_FILE = Path(__file__).resolve().parents[1] / "data" / "playbooks.json"

Action = Literal["call_bank", "report"]

# Money or credentials are involved: the bank comes first (constitution IV).
BANK_FIRST_SITUATIONS = ("sent_money", "shared_code")
_TEMPLATE_PREFIXES = ("step.", "playbook.")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Step(_Model):
    action: Action | None = None


class Situation(_Model):
    urgent: bool
    steps: tuple[str, ...]
    variants: dict[str, tuple[str, ...]] = {}
    alone: bool = False  # used only when this is the user's single "yes"


class Playbooks(_Model):
    priority: tuple[str, ...]
    detect: dict[str, tuple[str, ...]]
    steps: dict[str, Step]
    by_type: dict[str, dict[str, Situation]]


def parse_playbooks(raw: dict[str, Any]) -> Playbooks:
    check_no_contacts(raw, "playbooks.json")
    books = Playbooks.model_validate({k: v for k, v in raw.items() if not k.startswith("_")})
    followups = load_followups()
    acted = followups.acted_keys
    if sorted(books.priority) != sorted(acted):
        raise ValueError("playbooks.json: priority must list every acted key exactly once")
    for scam, situations in books.by_type.items():
        if scam not in ScamType.__members__ or scam == "OK":
            raise ValueError(f"playbooks.json: unknown scam type {scam}")
        asked = [k for k in followups.by_type[scam] if k in acted]
        for key in asked:
            if key not in situations:
                raise ValueError(f"playbooks.json: {scam} needs steps for {key}")
        for key, situation in situations.items():
            if key not in asked:
                raise ValueError(f"playbooks.json: {scam} never asks about {key}")
            if situation.alone and key in BANK_FIRST_SITUATIONS:
                raise ValueError(f"playbooks.json: {scam}.{key} cannot be 'alone'")
            for name in situation.variants:
                if name not in books.detect:
                    raise ValueError(f"playbooks.json: unknown variant {name} in {scam}.{key}")
            for keys in (situation.steps, *situation.variants.values()):
                _check_steps(books, f"{scam}.{key}", key, keys)
    return books


def _check_steps(books: Playbooks, where: str, situation: str, keys: tuple[str, ...]) -> None:
    if not keys:
        raise ValueError(f"playbooks.json: no steps for {where}")
    for key in keys:
        if key not in books.steps:
            raise ValueError(f"playbooks.json: unknown step {key} in {where}")
    if len(set(keys)) != len(keys):
        raise ValueError(f"playbooks.json: a step is repeated in {where}")
    if situation in BANK_FIRST_SITUATIONS and books.steps[keys[0]].action != "call_bank":
        raise ValueError(f"playbooks.json: {where} must start with the bank call")


@lru_cache
def load_playbooks() -> Playbooks:
    return parse_playbooks(json.loads(_FILE.read_text(encoding="utf-8")))


@dataclass(frozen=True)
class StepPart:
    key: str
    title: str
    body: str
    action: Action | None


@dataclass(frozen=True)
class PlanPart:
    when: tuple[str, ...]  # the "yes" answers this plan is for, in priority order
    urgent: bool
    title: str
    sub: str
    steps: tuple[StepPart, ...]


@dataclass(frozen=True)
class PlaybookPart:
    open_label: str  # the button that opens the steps
    plans: tuple[PlanPart, ...]


def _variant(books: Playbooks, text: str) -> str | None:
    """The variant whose words the message holds. Plain word matching, never the model."""
    low = text.casefold()
    for name, words in books.detect.items():
        if any(w.casefold() in low for w in words):
            return name
    return None


def _join(
    books: Playbooks, situations: dict[str, Situation], said: tuple[str, ...], variant: str | None
) -> tuple[list[str], bool]:
    """Steps for these "yes" answers: one bank call, no repeats, the report step last."""
    used = [k for k in said if not situations[k].alone] if len(said) > 1 else list(said)
    used = used or list(said)
    keys: list[str] = []
    for situation in used:
        s = situations[situation]
        for key in s.variants.get(variant or "", s.steps):
            action = books.steps[key].action
            if key in keys or (action and any(books.steps[k].action == action for k in keys)):
                continue
            keys.append(key)
    keys.sort(key=lambda k: books.steps[k].action == "report")  # stable: only moves the report
    return keys, any(situations[k].urgent for k in used)


def build_playbook(scam_type: ScamType, text: str, lang: ReplyLanguage) -> PlaybookPart | None:
    """Plans for this scam type, or None when it has no playbook or `lang` lacks the wording."""
    books = load_playbooks()
    situations = books.by_type.get(scam_type.value)
    if situations is None:
        return None
    t = load_templates(lang)
    needed = {k for k in load_templates("en") if k.startswith(_TEMPLATE_PREFIXES)}
    if lang != "en" and not needed <= template_keys(lang):
        return None

    variant = _variant(books, text)
    ordered = [k for k in books.priority if k in situations]
    plans: list[PlanPart] = []
    for size in range(1, len(ordered) + 1):
        for said in combinations(ordered, size):
            keys, urgent = _join(books, situations, said, variant)
            tone = "urgent" if urgent else "calm"
            plans.append(
                PlanPart(
                    when=said,
                    urgent=urgent,
                    title=t[f"playbook.{tone}.title"],
                    sub=t[f"playbook.{tone}.sub"],
                    steps=tuple(
                        StepPart(
                            key=k,
                            title=t[f"step.{k}.title"],
                            body=t[f"step.{k}.body"],
                            action=books.steps[k].action,
                        )
                        for k in keys
                    ),
                )
            )
    return PlaybookPart(open_label=t["playbook.open"], plans=tuple(plans))
