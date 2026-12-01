"""Complaint field validation (spec 007 data-model.md "Field values"; FR-011, FR-012)."""

from __future__ import annotations

from datetime import date

import pytest

from app.complaints.fields import FieldError, display, required_fields, validate

TODAY = date(2026, 12, 1)


@pytest.mark.parametrize(
    ("raw", "value"),
    [
        ("25000", 25000),
        ("25,000", 25000),
        ("Rs. 25,000", 25000),
        ("LKR 25000.00", 25000),
        (1500, 1500),
    ],
)
def test_amount_accepts_plain_rupee_amounts(raw: object, value: int) -> None:
    assert validate("amount_lost", raw, today=TODAY) == value


@pytest.mark.parametrize("raw", ["0", "-5", "abc", "", "100000001", "25k", True])
def test_amount_rejects_non_amounts(raw: object) -> None:
    with pytest.raises(FieldError):
        validate("amount_lost", raw, today=TODAY)


def test_date_must_be_iso_not_future_and_within_two_years() -> None:
    assert validate("date_lost", "2026-11-30", today=TODAY) == "2026-11-30"
    assert validate("date_lost", "2026-12-01", today=TODAY) == "2026-12-01"
    for bad in ["2026-12-02", "2024-11-30", "30/11/2026", "last night", ""]:
        with pytest.raises(FieldError):
            validate("date_lost", bad, today=TODAY)


def test_bank_is_a_known_code_or_other_with_text() -> None:
    assert validate("bank", "BOC", today=TODAY) == "BOC"
    assert validate("bank", "other:Some Credit Co", today=TODAY) == "other:Some Credit Co"
    assert display("bank", "BOC") == "Bank of Ceylon"
    assert display("bank", "other:Some Credit Co") == "Some Credit Co"
    for bad in ["XYZ", "other:", "other:" + "x" * 61, "SLIC"]:
        with pytest.raises(FieldError):
            validate("bank", bad, today=TODAY)


def test_insurer_uses_the_insurer_list() -> None:
    assert validate("insurer", "SLIC", today=TODAY) == "SLIC"
    with pytest.raises(FieldError):
        validate("insurer", "BOC", today=TODAY)


def test_last4_is_exactly_four_digits() -> None:
    assert validate("card_last4", "1234", today=TODAY) == "1234"
    for bad in ["123", "12345", "12a4", ""]:
        with pytest.raises(FieldError):
            validate("card_last4", bad, today=TODAY)


def test_text_is_trimmed_limited_and_masked() -> None:
    assert validate("transaction_ref", "  FT123  ", today=TODAY) == "FT123"
    with pytest.raises(FieldError):
        validate("transaction_ref", "x" * 1001, today=TODAY)
    with pytest.raises(FieldError):
        validate("transaction_ref", "   ", today=TODAY)
    masked = validate("what_happened", "they asked my OTP 482913 and I gave it", today=TODAY)
    assert isinstance(masked, str)
    assert "482913" not in masked


def test_choice_must_be_one_of_the_options() -> None:
    assert validate("payment_method", "card", today=TODAY) == "card"
    with pytest.raises(FieldError):
        validate("payment_method", "bitcoin", today=TODAY)


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(FieldError):
        validate("shoe_size", "42", today=TODAY)


def test_required_fields_union_in_order() -> None:
    got = required_fields(["BANK", "POLICE"], {"sent_money": True, "shared_code": True})
    assert got == [
        "what_happened",
        "amount_lost",
        "date_lost",
        "payment_method",
        "bank",
        "card_last4",
        "transaction_ref",
    ]


def test_money_fields_dropped_when_no_money_was_lost() -> None:
    got = required_fields(["BANK", "CYBER"], {"opened_link": True, "shared_code": True})
    assert "amount_lost" not in got and "transaction_ref" not in got
    assert "bank" in got and "card_last4" in got  # a code was shared: the bank is involved


def test_bank_fields_dropped_when_no_answer_involves_the_bank() -> None:
    got = required_fields(["BANK", "CYBER"], {})
    assert got == ["what_happened", "account_hijacked"]
