import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scrapers.email_extractor import extract_emails, merge_emails


def test_extract_basic_email():
    text = "Contactez-nous à contact@hotel-colbert.mg pour toute réservation."
    assert extract_emails(text) == ["contact@hotel-colbert.mg"]


def test_extract_multiple_unique_emails():
    text = "info@example-hotel.mg ou reservation@example-hotel.mg. info@example-hotel.mg"
    emails = extract_emails(text)
    assert emails == ["info@example-hotel.mg", "reservation@example-hotel.mg"]


def test_ignores_placeholder_domains():
    text = "test@example.com et admin@sentry.io ne doivent pas être extraits"
    assert extract_emails(text) == []


def test_ignores_image_like_false_positives():
    text = "background-image: url(logo@2x.png); contact@realsite.mg"
    emails = extract_emails(text)
    assert "contact@realsite.mg" in emails
    assert not any(e.endswith(".png") for e in emails)


def test_extract_emails_empty_text():
    assert extract_emails("") == []
    assert extract_emails(None) == []


def test_merge_emails():
    primary, additional = merge_emails("a@x.mg", ["a@x.mg", "b@x.mg"])
    assert primary == "a@x.mg"
    assert additional == "b@x.mg"


if __name__ == "__main__":
    test_extract_basic_email()
    test_extract_multiple_unique_emails()
    test_ignores_placeholder_domains()
    test_ignores_image_like_false_positives()
    test_extract_emails_empty_text()
    test_merge_emails()
    print("test_email_extractor.py: OK")
