"""Reply language selection (research R6)."""

from app.pipeline.language import pick_reply_language, script_language
from app.schemas import Language

SINHALA = "ඔබගේ ගිණුම අත්හිටුවා ඇත"
TAMIL = "உங்கள் கணக்கு முடக்கப்பட்டுள்ளது"
ENGLISH = "Your account has been suspended"


def test_script_detection() -> None:
    assert script_language(SINHALA) == "si"
    assert script_language(TAMIL) == "ta"
    assert script_language(ENGLISH) == "en"


def test_too_few_letters_is_unknown() -> None:
    assert script_language("123 456 !!") is None
    assert script_language("") is None


def test_mostly_sinhala_with_english_words_is_sinhala() -> None:
    assert script_language(f"{SINHALA} OTP code BOC {SINHALA}") == "si"


def test_native_script_wins_over_model() -> None:
    assert pick_reply_language(SINHALA, Language.EN) == "si"
    assert pick_reply_language(TAMIL, Language.EN) == "ta"


def test_latin_text_uses_model_language() -> None:
    assert pick_reply_language("machan code eka ewanna", Language.SI_LATN) == "si"
    assert pick_reply_language("anna code anuppunga", Language.TA_LATN) == "ta"
    assert pick_reply_language(ENGLISH, Language.EN) == "en"


def test_latin_text_without_model_is_english() -> None:
    assert pick_reply_language("machan code eka ewanna", None) == "en"


def test_no_letters_and_no_model_is_english() -> None:
    assert pick_reply_language("0771234567", None) == "en"
