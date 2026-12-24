import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from processing.normalizer import normalize_name, normalize_city, clean_whitespace


def test_normalize_name_basic():
    assert normalize_name("Hôtel Colbert") == normalize_name("HOTEL COLBERT")


def test_normalize_name_removes_accents_and_punctuation():
    result = normalize_name("Café-Restaurant L'Étoile !!")
    assert "é" not in result
    assert "!" not in result


def test_normalize_name_none():
    assert normalize_name(None) is None
    assert normalize_name("") is None


def test_normalize_name_stopwords_ignored():
    a = normalize_name("Hotel Colbert")
    b = normalize_name("Colbert")
    assert a == b


def test_normalize_city():
    assert normalize_city("Antsirabé") == "antsirabe"
    assert normalize_city(None) is None


def test_clean_whitespace():
    assert clean_whitespace("  Hello   World  ") == "Hello World"
    assert clean_whitespace(None) is None
    assert clean_whitespace("   ") is None


if __name__ == "__main__":
    test_normalize_name_basic()
    test_normalize_name_removes_accents_and_punctuation()
    test_normalize_name_none()
    test_normalize_name_stopwords_ignored()
    test_normalize_city()
    test_clean_whitespace()
    print("test_normalizer.py: OK")
