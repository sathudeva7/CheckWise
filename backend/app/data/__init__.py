"""Loaders for the reviewed data files in this folder.

These files are safety-critical (CODEOWNERS): the bot's hotline numbers and reply
wording come from here, never from the model.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

_DIR = Path(__file__).resolve().parent


def _load(name: str) -> dict[str, Any]:
    return json.loads((_DIR / name).read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Contact:
    id: str
    org: str
    purposes: tuple[str, ...]
    phones: tuple[str, ...]
    email: str | None
    url: str | None
    note: str | None
    source: str
    verified_on: str | None


@lru_cache
def load_directory(*, require_verified: bool) -> tuple[Contact, ...]:
    """In production, only contacts the team has verified are returned."""
    contacts = tuple(
        Contact(
            id=e["id"],
            org=e["org"],
            purposes=tuple(e["purposes"]),
            phones=tuple(e["phones"]),
            email=e.get("email"),
            url=e.get("url"),
            note=e.get("note"),
            source=e["source"],
            verified_on=e.get("verified_on"),
        )
        for e in _load("directory.json")["entries"]
    )
    if require_verified:
        return tuple(c for c in contacts if c.verified_on)
    return contacts


@lru_cache
def load_templates(lang: str) -> dict[str, str]:
    """Reply blocks for a language. Missing keys fall back to English."""
    english = {k: v for k, v in _load("templates/en.json").items() if not k.startswith("_")}
    if lang == "en":
        return english
    path = _DIR / "templates" / f"{lang}.json"
    local = _load(f"templates/{lang}.json") if path.exists() else {}
    return {**english, **{k: v for k, v in local.items() if not k.startswith("_")}}


@lru_cache
def template_keys(lang: str) -> frozenset[str]:
    """The keys a language's own file holds, with no English fallback: what is really translated."""
    path = _DIR / "templates" / f"{lang}.json"
    local = _load(f"templates/{lang}.json") if path.exists() else {}
    return frozenset(k for k in local if not k.startswith("_"))


@lru_cache
def load_scam_types() -> tuple[dict[str, str], ...]:
    return tuple(_load("scam_types.json")["types"])


@lru_cache
def load_bank_domains() -> tuple[dict[str, Any], ...]:
    return tuple(_load("bank_domains.json")["domains"])
