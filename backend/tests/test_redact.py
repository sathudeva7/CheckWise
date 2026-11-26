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


def test_plain_text_untouched() -> None:
    text = "Your BOC account will be suspended, click http://boc-verify.top"
    assert redact(text).text == text
