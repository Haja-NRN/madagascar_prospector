"""
scrapers/phone_extractor.py
============================
Détection et normalisation des numéros de téléphone malgaches.

Formats malgaches courants :
  034 XX XXX XX
  032 XX XXX XX
  033 XX XXX XX
  038 XX XXX XX
  +261 34 XX XXX XX
  0261...

Format cible : +261XXXXXXXXX (9 chiffres après l'indicatif pays).
"""

from __future__ import annotations
import re

# Préfixes mobiles valides à Madagascar (2ème/3ème chiffre après le 0)
VALID_MOBILE_PREFIXES = {"32", "33", "34", "37", "38"}

# Capture les séquences ressemblant à un numéro : au moins 7 chiffres,
# éventuellement séparés par espaces / points / tirets, avec indicatif optionnel.
_PHONE_CANDIDATE_RE = re.compile(
    r"(?:\+?261|0)[\s.\-]?(\d[\s.\-]?){8,9}"
)

_TEL_LINK_RE = re.compile(r'tel:([+\d\s().\-]{7,20})', re.IGNORECASE)


def _digits_only(raw: str) -> str:
    return re.sub(r"\D", "", raw)


def normalize_phone(raw: str | None) -> str | None:
    """
    Normalise un numéro brut vers +261XXXXXXXXX.
    Retourne None si la chaîne ne ressemble pas à un numéro malgache plausible
    (évite les faux positifs : trop court/long, préfixe mobile invalide).
    """
    if not raw:
        return None

    digits = _digits_only(raw)

    # Retire l'indicatif pays s'il est présent (261)
    if digits.startswith("261"):
        digits = digits[3:]
    elif digits.startswith("0261"):
        digits = digits[4:]

    # Retire le 0 initial (format national -> local)
    if digits.startswith("0"):
        digits = digits[1:]

    # Un numéro mobile malgache local fait 9 chiffres : ex 34 12 345 67
    if len(digits) != 9:
        return None

    prefix = digits[:2]
    if prefix not in VALID_MOBILE_PREFIXES:
        return None

    return f"+261{digits}"


def extract_phones(text: str) -> list[str]:
    """
    Extrait tous les numéros plausibles d'un texte (HTML brut ou texte visible),
    y compris depuis les liens tel:. Retourne une liste de numéros normalisés,
    dédupliqués, dans l'ordre de première apparition.
    """
    if not text:
        return []

    found: list[str] = []
    seen: set[str] = set()

    for match in _TEL_LINK_RE.finditer(text):
        normalized = normalize_phone(match.group(1))
        if normalized and normalized not in seen:
            seen.add(normalized)
            found.append(normalized)

    for match in _PHONE_CANDIDATE_RE.finditer(text):
        normalized = normalize_phone(match.group(0))
        if normalized and normalized not in seen:
            seen.add(normalized)
            found.append(normalized)

    return found


def merge_phones(existing: str | None, new_numbers: list[str]) -> tuple[str | None, str | None]:
    """
    Fusionne un numéro principal existant avec de nouveaux numéros trouvés,
    sans doublon. Retourne (phone_principal, additional_phones_joined).
    """
    all_numbers: list[str] = []
    if existing:
        all_numbers.append(existing)
    for n in new_numbers:
        if n not in all_numbers:
            all_numbers.append(n)

    if not all_numbers:
        return None, None

    primary = all_numbers[0]
    additional = all_numbers[1:]
    return primary, "; ".join(additional) if additional else None
