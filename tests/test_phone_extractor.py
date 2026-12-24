import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scrapers.phone_extractor import normalize_phone, extract_phones, merge_phones


def test_normalize_local_format():
    assert normalize_phone("034 12 345 67") == "+261341234567"


def test_normalize_international_format():
    assert normalize_phone("+261 34 12 345 67") == "+261341234567"


def test_normalize_invalid_prefix_rejected():
    assert normalize_phone("099 12 345 67") is None


def test_normalize_too_short_rejected():
    assert normalize_phone("034 12 34") is None


def test_normalize_none_and_empty():
    assert normalize_phone(None) is None
    assert normalize_phone("") is None


def test_extract_phones_from_text():
    text = "Appelez-nous au 034 12 345 67 ou au 033 98 765 43. Fax: 020 22 111 22"
    phones = extract_phones(text)
    assert "+261341234567" in phones
    assert "+261339876543" in phones


def test_extract_phones_from_tel_link():
    html = '<a href="tel:+261321234567">Appeler</a>'
    phones = extract_phones(html)
    assert phones == ["+261321234567"]


def test_merge_phones_no_duplicates():
    primary, additional = merge_phones("+261341234567", ["+261341234567", "+261339876543"])
    assert primary == "+261341234567"
    assert additional == "+261339876543"


def test_merge_phones_empty():
    primary, additional = merge_phones(None, [])
    assert primary is None
    assert additional is None


if __name__ == "__main__":
    test_normalize_local_format()
    test_normalize_international_format()
    test_normalize_invalid_prefix_rejected()
    test_normalize_too_short_rejected()
    test_normalize_none_and_empty()
    test_extract_phones_from_text()
    test_extract_phones_from_tel_link()
    test_merge_phones_no_duplicates()
    test_merge_phones_empty()
    print("test_phone_extractor.py: OK")
