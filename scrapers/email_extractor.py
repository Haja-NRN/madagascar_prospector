"""
scrapers/email_extractor.py
=============================
Extraction d'adresses email publiques depuis du texte HTML.

Filtre les faux positifs courants : emails "image" (ex: xxx@2x.png confondu
par des regex trop larges), adresses provenant de librairies JS tierces,
adresses de type "example.com", "sentry.io", "wixpress.com", etc.
"""

from __future__ import annotations
import re

_EMAIL_RE = re.compile(
    r"[a-zA-Z0-9][a-zA-Z0-9._%+\-]*@[a-zA-Z0-9][a-zA-Z0-9.\-]*\.[a-zA-Z]{2,}"
)

# Domaines/motifs à ignorer car ce ne sont jamais de vrais contacts d'entreprise
_IGNORED_DOMAIN_SUBSTRINGS = (
    "example.com", "example.org", "domain.com", "yourdomain.com",
    "sentry.io", "wixpress.com", "godaddy.com", "cloudflare.com",
    "schema.org", "w3.org", "gstatic.com", "googleapis.com",
    "wordpress.org", "wp.com",
)

# Extensions de fichiers parfois capturées par erreur par des regex trop permissives
_IGNORED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")


def _is_valid_email(email: str) -> bool:
    email_lower = email.lower()

    if any(domain in email_lower for domain in _IGNORED_DOMAIN_SUBSTRINGS):
        return False

    if any(email_lower.endswith(ext) for ext in _IGNORED_EXTENSIONS):
        return False

    # Une adresse email ne doit pas contenir deux arobases ou motifs invalides
    if email_lower.count("@") != 1:
        return False

    local, _, domain = email_lower.partition("@")
    if len(local) < 2 or "." not in domain:
        return False

    return True


def extract_emails(text: str) -> list[str]:
    """Extrait les emails valides et uniques d'un texte, dans l'ordre d'apparition."""
    if not text:
        return []

    found: list[str] = []
    seen: set[str] = set()

    for match in _EMAIL_RE.finditer(text):
        candidate = match.group(0).strip().strip(".,;:")
        if _is_valid_email(candidate) and candidate.lower() not in seen:
            seen.add(candidate.lower())
            found.append(candidate)

    return found


def merge_emails(existing: str | None, new_emails: list[str]) -> tuple[str | None, str | None]:
    """Fusionne un email principal existant avec de nouveaux emails trouvés, sans doublon."""
    all_emails: list[str] = []
    if existing:
        all_emails.append(existing)
    for e in new_emails:
        if e.lower() not in (x.lower() for x in all_emails):
            all_emails.append(e)

    if not all_emails:
        return None, None

    primary = all_emails[0]
    additional = all_emails[1:]
    return primary, "; ".join(additional) if additional else None
