"""Helpers of the Gemini message generator (spec 006 T012)."""

import pytest

from eval.classifier.generate import script_lang, zero_mask


def test_zero_mask_keeps_shape_and_first_three_digits() -> None:
    assert zero_mask("Call 077 123 4567") == "Call 077 000 0000"
    assert (
        zero_mask("acc 1234567890, Rs 5,000, code 482913")
        == "acc 1230000000, Rs 5,000, code 482913"
    )


@pytest.mark.parametrize(
    ("wanted", "text", "expected"),
    [
        ("si", "ඔබගේ BOC ගිණුම අත්හිටුවා ඇත. වහාම තහවුරු කරන්න", "si"),
        ("si", "Oba Toyota Car ekak dinuwa. Clearance fee eka gewanna", "si-Latn"),
        ("ta", "உங்கள் கணக்கு முடக்கப்பட்டுள்ளது, உடனே இணைப்பை அழுத்தவும்", "ta"),
        ("ta", "Sampath Bank account suspend aagi irukku. Click pannunkal", "ta-Latn"),
        ("en", "Your account is suspended", "en"),
        ("si-Latn", "Machan code eka ewanna", "si-Latn"),
    ],
)
def test_script_lang_relabels_messages_in_the_wrong_script(
    wanted: str, text: str, expected: str
) -> None:
    assert script_lang(text, wanted) == expected


def test_a_few_script_words_in_an_english_message_do_not_count() -> None:
    text = "Dear customer your account is blocked today, please verify now at the link ඔබ"
    assert script_lang(text, "si") == "si-Latn"
