"""Complaint form fields: parsing and validation (spec 007 data-model.md "Field values").

Every value, whether the user typed it or the helper extracted it, passes `validate` before it
is used. A value that fails is rejected, never "fixed" (constitution III). A field with no
value stays empty: there are no defaults.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime, timedelta, timezone

from app.complaints.data import load_complaint_fields, load_institutions
from app.pipeline.redact import redact

COLOMBO = timezone(timedelta(hours=5, minutes=30))  # Sri Lanka has no daylight saving
MAX_AMOUNT = 100_000_000
MAX_TEXT = 1000
MAX_OTHER = 60
OTHER = "other:"

FieldValue = int | str | bool


class FieldError(ValueError):
    """The value does not fit the field. `reason` is a template-friendly key."""

    def __init__(self, field: str, reason: str) -> None:
        super().__init__(f"{field}: {reason}")
        self.field = field
        self.reason = reason


def today_in_sri_lanka() -> date:
    return datetime.now(COLOMBO).date()


_AMOUNT = re.compile(r"^(?:rs\.?|lkr|රු\.?|ரூ\.?)?\s*([\d,]+)(?:\.(\d{1,2}))?\s*(?:/=|/-)?$", re.I)


def _amount(field: str, raw: object) -> int:
    if isinstance(raw, bool):
        raise FieldError(field, "not_a_number")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str):
        m = _AMOUNT.match(raw.strip())
        if not m:
            raise FieldError(field, "not_a_number")
        digits = m.group(1).replace(",", "")
        if not digits:
            raise FieldError(field, "not_a_number")
        value = int(digits)
    else:
        raise FieldError(field, "not_a_number")
    if value <= 0 or value > MAX_AMOUNT:
        raise FieldError(field, "out_of_range")
    return value


def _date(field: str, raw: object, today: date) -> str:
    if not isinstance(raw, str):
        raise FieldError(field, "not_a_date")
    try:
        d = date.fromisoformat(raw.strip())
    except ValueError:
        raise FieldError(field, "not_a_date") from None
    if d > today:
        raise FieldError(field, "in_the_future")
    if d < today - timedelta(days=730):
        raise FieldError(field, "too_old")
    return d.isoformat()


def _institution(field: str, raw: object, codes: Mapping[str, str]) -> str:
    if not isinstance(raw, str):
        raise FieldError(field, "unknown")
    value = raw.strip()
    if value.startswith(OTHER):
        name = value[len(OTHER) :].strip()
        if not name or len(name) > MAX_OTHER:
            raise FieldError(field, "unknown")
        return OTHER + name
    if value not in codes:
        raise FieldError(field, "unknown")
    return value


def _text(field: str, raw: object) -> str:
    if not isinstance(raw, str):
        raise FieldError(field, "empty")
    value = raw.strip()
    if not value:
        raise FieldError(field, "empty")
    if len(value) > MAX_TEXT:
        raise FieldError(field, "too_long")
    return redact(value).text


def _yesno(field: str, raw: object) -> bool:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str) and raw.strip().lower() in ("yes", "no"):
        return raw.strip().lower() == "yes"
    raise FieldError(field, "not_yes_no")


def _banks() -> dict[str, str]:
    return {b.code: b.name for b in load_institutions().banks}


def _insurers() -> dict[str, str]:
    return {i.code: i.name for i in load_institutions().insurers}


def validate(field: str, raw: object, *, today: date | None = None) -> FieldValue:
    """The clean value for `field`, or FieldError. Text values come back masked."""
    spec = load_complaint_fields().fields.get(field)
    if spec is None:
        raise FieldError(field, "unknown_field")
    today = today or today_in_sri_lanka()
    match spec.kind:
        case "amount":
            return _amount(field, raw)
        case "date":
            return _date(field, raw, today)
        case "bank":
            return _institution(field, raw, _banks())
        case "insurer":
            return _institution(field, raw, _insurers())
        case "last4":
            if not isinstance(raw, str) or not re.fullmatch(r"\d{4}", raw.strip()):
                raise FieldError(field, "not_last4")
            return raw.strip()
        case "choice":
            if not isinstance(raw, str) or raw.strip() not in spec.options:
                raise FieldError(field, "not_an_option")
            return raw.strip()
        case "yesno":
            return _yesno(field, raw)
        case "text":
            return _text(field, raw)


def display(field: str, value: FieldValue) -> str:
    """How a confirmed value reads in a statement or on screen (language-neutral)."""
    spec = load_complaint_fields().fields[field]
    if spec.kind in ("bank", "insurer") and isinstance(value, str):
        if value.startswith(OTHER):
            return value[len(OTHER) :]
        names = _banks() if spec.kind == "bank" else _insurers()
        return names.get(value, value)
    if spec.kind == "amount" and isinstance(value, int):
        return f"LKR {value:,}"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def required_fields(departments: list[str], answers: Mapping[str, bool]) -> list[str]:
    """The fields this complaint needs: the union over its departments, in form order."""
    cf = load_complaint_fields()
    wanted: set[str] = set()
    for dept in departments:
        wanted.update(cf.required_by.get(dept, ()))
    money = bool(answers.get("sent_money"))
    bank = money or bool(answers.get("used_bank_card")) or bool(answers.get("shared_code"))
    if not money:
        wanted -= set(cf.only_if_money_lost)
    if not bank:
        wanted -= set(cf.only_if_bank_involved)
    return sorted(wanted, key=lambda k: cf.fields[k].order)
