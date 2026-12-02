"""Loaders for the complaint desk's reviewed data files (spec 007, contracts/data-files.md).

departments.json, followups.json, complaint_fields.json and institutions.json live in
`app/data/`. They are validated here once, and any mistake stops the API from starting. None
of them may hold a phone number, email or link: contacts come only from directory.json
(constitution IV).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.schemas import ScamType

_DIR = Path(__file__).resolve().parents[1] / "data"

FieldKind = Literal["text", "amount", "date", "bank", "insurer", "last4", "choice", "yesno"]

_PHONE = re.compile(r"(?<!\d)(?:\+94|0)\d{2}[ -]?\d{3}[ -]?\d{4}(?!\d)|(?<!\d)\d{9,}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_URL = re.compile(r"https?://|www\.", re.IGNORECASE)


def _read(name: str) -> dict[str, Any]:
    return json.loads((_DIR / name).read_text(encoding="utf-8"))


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def check_no_contacts(raw: dict[str, Any], name: str) -> None:
    """Raise if any string in the file looks like a phone number, email or link."""
    for s in _strings(raw):
        if _PHONE.search(s) or _EMAIL.search(s) or _URL.search(s):
            raise ValueError(f"{name}: contact details are not allowed here: {s[:60]!r}")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- departments.json ---------------------------------------------------------------------


class Department(_Model):
    code: str
    counterpart: str
    active: bool


class Route(_Model):
    always: tuple[str, ...]
    money_lost: tuple[str, ...]
    bank_used: tuple[str, ...]


class Departments(_Model):
    departments: tuple[Department, ...]
    routing: dict[str, Route]

    @property
    def codes(self) -> tuple[str, ...]:
        return tuple(d.code for d in self.departments)

    @property
    def active_codes(self) -> tuple[str, ...]:
        return tuple(d.code for d in self.departments if d.active)


def parse_departments(raw: dict[str, Any]) -> Departments:
    body = {k: v for k, v in raw.items() if not k.startswith("_")}
    depts = Departments.model_validate(body)
    known = set(depts.codes)
    for t in ScamType:
        if t is not ScamType.OK and t.value not in depts.routing:
            raise ValueError(f"departments.json: no routing for scam type {t.value}")
    for scam, route in depts.routing.items():
        if scam not in ScamType.__members__:
            raise ValueError(f"departments.json: unknown scam type {scam}")
        for code in (*route.always, *route.money_lost, *route.bank_used):
            if code not in known:
                raise ValueError(f"departments.json: unknown department {code} in {scam}")
        if not route.always:
            raise ValueError(f"departments.json: {scam} needs at least one 'always' department")
    return depts


# --- followups.json -----------------------------------------------------------------------

FOLLOWUP_KEYS = ("opened_link", "shared_code", "installed_app", "sent_money", "used_bank_card")


class Followups(_Model):
    acted_keys: tuple[str, ...]
    by_type: dict[str, tuple[str, ...]]


def parse_followups(raw: dict[str, Any]) -> Followups:
    body = {k: v for k, v in raw.items() if not k.startswith("_")}
    f = Followups.model_validate(body)
    for key in f.acted_keys:
        if key not in FOLLOWUP_KEYS:
            raise ValueError(f"followups.json: unknown acted key {key}")
    for scam, keys in f.by_type.items():
        if scam not in ScamType.__members__ or scam == "OK":
            raise ValueError(f"followups.json: unknown scam type {scam}")
        for key in keys:
            if key not in FOLLOWUP_KEYS:
                raise ValueError(f"followups.json: unknown question {key} for {scam}")
    for t in ScamType:
        if t is not ScamType.OK and not f.by_type.get(t.value):
            raise ValueError(f"followups.json: no questions for scam type {t.value}")
    return f


# --- complaint_fields.json ----------------------------------------------------------------


class FieldSpec(_Model):
    kind: FieldKind
    order: int
    options: tuple[str, ...] = ()


class ComplaintFields(_Model):
    fields: dict[str, FieldSpec]
    required_by: dict[str, tuple[str, ...]]
    only_if_money_lost: tuple[str, ...]
    only_if_bank_involved: tuple[str, ...]


def parse_complaint_fields(
    raw: dict[str, Any], *, departments: Departments | None = None
) -> ComplaintFields:
    body = {k: v for k, v in raw.items() if not k.startswith("_")}
    cf = ComplaintFields.model_validate(body)
    known_depts = set((departments or load_departments()).codes)
    for dept, keys in cf.required_by.items():
        if dept not in known_depts:
            raise ValueError(f"complaint_fields.json: unknown department {dept}")
        for key in keys:
            if key not in cf.fields:
                raise ValueError(f"complaint_fields.json: unknown field {key} for {dept}")
    for key in (*cf.only_if_money_lost, *cf.only_if_bank_involved):
        if key not in cf.fields:
            raise ValueError(f"complaint_fields.json: unknown field {key}")
    for key, spec in cf.fields.items():
        if spec.kind == "choice" and not spec.options:
            raise ValueError(f"complaint_fields.json: choice field {key} needs options")
    return cf


# --- institutions.json --------------------------------------------------------------------


class Institution(_Model):
    code: str
    name: str


class Institutions(_Model):
    banks_source: str
    banks: tuple[Institution, ...]
    insurers_source: str
    insurers: tuple[Institution, ...]


def parse_institutions(raw: dict[str, Any]) -> Institutions:
    body = {k: v for k, v in raw.items() if not k.startswith("_")}
    return Institutions.model_validate(body)


# --- Cached loaders -----------------------------------------------------------------------


@lru_cache
def load_departments() -> Departments:
    raw = _read("departments.json")
    check_no_contacts(raw, "departments.json")
    return parse_departments(raw)


@lru_cache
def load_followups() -> Followups:
    raw = _read("followups.json")
    check_no_contacts(raw, "followups.json")
    return parse_followups(raw)


@lru_cache
def load_complaint_fields() -> ComplaintFields:
    raw = _read("complaint_fields.json")
    check_no_contacts(raw, "complaint_fields.json")
    return parse_complaint_fields(raw)


@lru_cache
def load_institutions() -> Institutions:
    raw = _read("institutions.json")
    check_no_contacts({k: v for k, v in raw.items() if not k.endswith("_source")}, "institutions")
    return parse_institutions(raw)


def load_all() -> None:
    """Validate every file; called at API startup so a bad file stops the API."""
    load_departments()
    load_followups()
    load_complaint_fields()
    load_institutions()
