from app.pipeline.redact import redact


def test_masks_otp_after_keyword() -> None:
    r = redact("Your OTP is 482913. Do not share it.")
    assert "482913" not in r.text
    assert "[OTP REDACTED]" in r.text


def test_masks_code_before_keyword() -> None:
    r = redact("482913 is your verification code")
    assert "482913" not in r.text


def test_masks_pin_and_cvv() -> None:
    assert "4321" not in redact("my PIN 4321").text
    assert "[CVV REDACTED]" in redact("CVV: 987").text


def test_card_keeps_last_four_only() -> None:
    r = redact("card 4111 1111 1111 1111 please")
    assert "4111 1111 1111 1111" not in r.text
    assert "••••1111" in r.text
    assert "card" in r.redacted


def test_password_masked() -> None:
    r = redact("password: hunter2!")
    assert "hunter2" not in r.text


def test_phone_numbers_are_not_secrets() -> None:
    text = "Send the code to 077 123 4567 or +94 77 123 4567"
    r = redact(text)
    assert "077 123 4567" in r.text
    assert "+94 77 123 4567" in r.text


def test_non_card_long_number_left_for_account_extraction() -> None:
    r = redact("account 1234567890123")  # fails the Luhn check, so not a card
    assert "1234567890123" in r.text


def test_card_layout_is_masked_even_when_the_check_digit_is_wrong() -> None:
    # A mistyped or made-up card number is still written like a card: 4-6-5 (AMEX) and 4-4-4-4.
    amex = redact("Card 1234 123456 12345 will be charged")
    assert "1234 123456 12345" not in amex.text
    assert "[CARD ••••2345]" in amex.text
    assert "card" in amex.redacted
    dashed = redact("card 1234-5678-9012-3456 please")
    assert "1234-5678-9012-3456" not in dashed.text
    assert "[CARD ••••3456]" in dashed.text


def test_ungrouped_or_oddly_grouped_numbers_still_need_the_check_digit() -> None:
    # Account numbers are indicators: without the card layout, only a valid card is masked.
    for text in ("account 123412345612345", "account 12345 67890 12345", "ref 1234 5678 9012"):
        assert redact(text).text == text


def test_plain_text_untouched() -> None:
    text = "Your BOC account will be suspended, click http://boc-verify.top"
    assert redact(text).text == text


# --- NIC numbers (spec 007 research R4b) ------------------------------------------------


def test_old_nic_keeps_last_four_digits() -> None:
    r = redact("my NIC is 912345678V please help")
    assert "912345678" not in r.text
    assert "[NIC ••••5678]" in r.text
    assert "nic" in r.redacted


def test_old_nic_with_x_and_lowercase() -> None:
    assert "[NIC ••••5678]" in redact("ID 915555678x").text


def test_new_nic_keeps_last_four_digits() -> None:
    r = redact("NIC 199123456789 and my name")
    assert "199123456789" not in r.text
    assert "[NIC ••••6789]" in r.text


def test_womens_day_numbers_are_nics_too() -> None:
    # Day of year + 500 for women: 199175012345 has day 750.
    assert "[NIC ••••2345]" in redact("199175012345").text


def test_twelve_digits_that_cannot_be_a_nic_are_left_alone() -> None:
    # Day 999 is not a NIC day; it may be an account number (an indicator).
    assert redact("account 200199912345").text == "account 200199912345"
    # Does not start with 19 or 20.
    assert redact("ref 551234567890").text == "ref 551234567890"


def test_nine_digits_without_a_letter_are_not_an_old_nic() -> None:
    assert redact("ref 912345678 ok").text == "ref 912345678 ok"
