"""The family contact's name and email (app/family/contact.py): what may be stored and emailed."""

import pytest

from app.family.contact import ContactError, clean_email, clean_name


@pytest.mark.parametrize("name", ["Appa", "අම්මා", "அப்பா", "Mary-Ann O'Neil", "  Sunil   Perera "])
def test_a_name_in_any_script_is_kept(name: str) -> None:
    assert clean_name(name) == " ".join(name.split())


@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        "-",
        "Call 0771234567",
        "evil.com",
        "http://evil.example/pay",
        "Appa <b>",
        "Your bank: act now!",
        "a@b",
        "x" * 41,
    ],
)
def test_a_name_that_could_carry_a_link_or_number_is_refused(name: str) -> None:
    with pytest.raises(ContactError) as e:
        clean_name(name)
    assert e.value.field == "name"


def test_an_email_is_trimmed_and_kept() -> None:
    assert clean_email("  son.perera+family@example.com ") == "son.perera+family@example.com"


@pytest.mark.parametrize(
    "email",
    [
        "",
        "son",
        "son@example",
        "son perera@example.com",
        "son@example.com\nBcc: other@example.com",
        "son@example.com,other@example.com",
        "son..perera@example.com",
        "<son@example.com>",
        "a" * 250 + "@example.com",
    ],
)
def test_a_bad_or_multiple_address_is_refused(email: str) -> None:
    with pytest.raises(ContactError) as e:
        clean_email(email)
    assert e.value.field == "email"
