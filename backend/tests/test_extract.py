from app.pipeline.extract import extract
from app.schemas import IndicatorKind


def test_urls_and_domains() -> None:
    f = extract("Click https://www.boc-lk-verify.com/login now, or visit sampath-help.top.")
    assert "https://www.boc-lk-verify.com/login" in f.values(IndicatorKind.URL)
    assert "sampath-help.top" in f.values(IndicatorKind.URL)
    assert f.domains == ["boc-lk-verify.com", "sampath-help.top"]


def test_sri_lankan_phones_normalised() -> None:
    f = extract("Call 077 123 4567, +94 71 859 2918 or 011-2300756")
    assert f.values(IndicatorKind.PHONE) == ["+94771234567", "+94718592918", "+94112300756"]


def test_account_and_amount() -> None:
    f = extract("Transfer Rs. 25,000 to account no 8001 2345 6789")
    assert f.values(IndicatorKind.AMOUNT) == ["LKR 25000"]
    assert f.values(IndicatorKind.ACCOUNT) == ["800123456789"]


def test_apk() -> None:
    f = extract("Open wedding_invitation.apk to see the photos")
    assert f.values(IndicatorKind.APP) == ["wedding_invitation.apk"]


def test_nothing_invented_from_plain_text() -> None:
    assert extract("Hi, are we still meeting for lunch?").indicators == []
