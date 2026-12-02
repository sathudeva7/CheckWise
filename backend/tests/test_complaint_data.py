"""The reviewed complaint data files (spec 007, contracts/data-files.md)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from app.complaints import data
from app.schemas import ScamType

DATA = Path(__file__).resolve().parents[1] / "app" / "data"


def _raw(name: str) -> dict[str, Any]:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def test_the_shipped_files_load() -> None:
    depts = data.load_departments()
    assert [d.code for d in depts.departments] == ["BANK", "INS", "POLICE", "CYBER", "TELCO"]
    assert data.load_followups().acted_keys
    assert "what_happened" in data.load_complaint_fields().fields
    assert any(b.code == "BOC" for b in data.load_institutions().banks)


def test_every_scam_type_except_ok_has_routing_and_followups() -> None:
    routing = data.load_departments().routing
    followups = data.load_followups().by_type
    for t in ScamType:
        if t is ScamType.OK:
            continue
        assert t.value in routing, t
        assert followups.get(t.value), t


def test_a_scam_type_without_routing_is_rejected() -> None:
    raw = _raw("departments.json")
    del raw["routing"]["BNK"]
    with pytest.raises(ValueError, match="BNK"):
        data.parse_departments(raw)


def test_an_unknown_department_in_routing_is_rejected() -> None:
    raw = _raw("departments.json")
    raw["routing"]["BNK"]["always"] = ["BANK", "NAVY"]
    with pytest.raises(ValueError, match="NAVY"):
        data.parse_departments(raw)


def test_an_unknown_followup_key_for_a_type_is_rejected() -> None:
    raw = _raw("followups.json")
    raw["by_type"]["BNK"] = ["opened_link", "danced"]
    with pytest.raises(ValueError, match="danced"):
        data.parse_followups(raw)


def test_an_unknown_field_in_required_by_is_rejected() -> None:
    raw = _raw("complaint_fields.json")
    raw["required_by"]["BANK"] = [*raw["required_by"]["BANK"], "shoe_size"]
    with pytest.raises(ValueError, match="shoe_size"):
        data.parse_complaint_fields(raw)


def test_required_by_must_name_known_departments() -> None:
    raw = _raw("complaint_fields.json")
    raw["required_by"]["NAVY"] = ["what_happened"]
    with pytest.raises(ValueError, match="NAVY"):
        data.parse_complaint_fields(raw)


@pytest.mark.parametrize(
    "name",
    ["departments.json", "followups.json", "complaint_fields.json", "institutions.json"],
)
@pytest.mark.parametrize(
    "contact",
    ["call 0112345678 now", "write to help@example.lk", "see https://example.lk/report"],
)
def test_no_contact_details_in_the_files(name: str, contact: str) -> None:
    raw = _raw(name)
    poisoned = copy.deepcopy(raw)
    poisoned["_readme"] = contact
    with pytest.raises(ValueError, match="contact"):
        data.check_no_contacts(poisoned, name)


def test_the_shipped_files_hold_no_contacts() -> None:
    for name in ["departments.json", "followups.json", "complaint_fields.json"]:
        data.check_no_contacts(_raw(name), name)
    # institutions.json may cite the official lists it came from, and nothing else.
    raw = _raw("institutions.json")
    data.check_no_contacts(
        {k: v for k, v in raw.items() if not k.endswith("_source")}, "institutions.json"
    )
