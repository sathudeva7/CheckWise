"""The labelled message set checker (spec 006 T004; contracts/message-set.md)."""

import json
from pathlib import Path
from typing import Any

import pytest

from eval.classifier.check_messages import check_files, check_record, unmasked_numbers


def rec(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "team-0001",
        "text": "Your BOC account is suspended. Verify at http://boc-verify-lk.top",
        "label": "scam",
        "scam_type": "BNK",
        "lang": "en",
        "origin": "real",
        "source": "team-consent",
        "licence": "consent",
        "reviewed_by": None,
    }
    base.update(over)
    return base


def test_a_valid_record_has_no_problems() -> None:
    assert check_record(rec()) == []
    assert check_record(rec(label="genuine", scam_type=None)) == []


@pytest.mark.parametrize(
    "field", ["id", "text", "label", "scam_type", "lang", "origin", "source", "licence"]
)
def test_missing_field(field: str) -> None:
    r = rec()
    del r[field]
    assert any(field in p for p in check_record(r))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("label", "spam"),
        ("lang", "fr"),
        ("origin", "fake"),
        ("scam_type", "XYZ"),
        ("scam_type", "OK"),  # genuine messages use null, not OK
    ],
)
def test_bad_values(field: str, value: str) -> None:
    assert check_record(rec(**{field: value}))


def test_scam_needs_a_type_and_genuine_has_none() -> None:
    assert check_record(rec(scam_type=None))
    assert check_record(rec(label="genuine", scam_type="BNK"))


def test_empty_text_is_refused() -> None:
    assert check_record(rec(text="   "))


@pytest.mark.parametrize(
    "text",
    [
        "Call 077 123 4567 now",
        "Account 1234567890 at BOC",
        "Card 4111 1111 1111 1111",
        "+94 11 234 5678",
    ],
)
def test_unmasked_personal_numbers_are_refused(text: str) -> None:
    assert unmasked_numbers(text)
    assert check_record(rec(text=text))


@pytest.mark.parametrize(
    "text",
    [
        "Call 077 000 0000 now",
        "Account 1230000000 at BOC",
        "Card 4000 0000 0000 0000",
        "Pay Rs 5,000 customs fee",
        "Your code is 000000",
        "Meet at 7 on 12/11",
    ],
)
def test_masked_numbers_and_amounts_are_allowed(text: str) -> None:
    assert unmasked_numbers(text) == []


def test_duplicate_ids_across_files(tmp_path: Path) -> None:
    for name in ("a.jsonl", "b.jsonl"):
        (tmp_path / name).write_text(json.dumps(rec()) + "\n", encoding="utf-8")
    problems = check_files(sorted(tmp_path.glob("*.jsonl")))
    assert any("duplicate" in p for p in problems)


def test_invalid_json_line_is_reported(tmp_path: Path) -> None:
    (tmp_path / "a.jsonl").write_text('{"id": "x"\n', encoding="utf-8")
    problems = check_files([tmp_path / "a.jsonl"])
    assert any("a.jsonl:1" in p for p in problems)


def test_a_valid_file_passes(tmp_path: Path) -> None:
    lines = [rec(id="t-1"), rec(id="t-2", label="genuine", scam_type=None, lang="si")]
    (tmp_path / "t.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8"
    )
    assert check_files([tmp_path / "t.jsonl"]) == []
