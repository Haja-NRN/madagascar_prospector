"""
processing/normalizer.py
==========================
Normalisation de texte utilisée principalement pour la déduplication
(noms d'établissements) et pour uniformiser certains champs.
"""

from __future__ import annotations
import re
from unidecode import unidecode

# Mots peu significatifs à ignorer lors de la comparaison de noms
_STOPWORDS = {
    "le", "la", "les", "de", "du", "des", "l", "d", "et", "the", "a", "an",
    "hotel", "restaurant", "cafe", "resort", "lodge", "guesthouse", "guest",
    "house",
}


def normalize_name(name: str | None) -> str | None:
    """
    Normalise un nom d'établissement pour comparaison :
    minuscules, suppression des accents, suppression de la ponctuation,
    espaces multiples réduits, mots non significatifs retirés.
    """
    if not name:
        return None

    text = unidecode(name).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    tokens = [t for t in text.split() if t and t not in _STOPWORDS]
    normalized = " ".join(tokens).strip()
    return normalized or None


def normalize_city(city: str | None) -> str | None:
    if not city:
        return None
    return unidecode(city).strip().lower()


def clean_whitespace(text: str | None) -> str | None:
    if not text:
        return None
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned or None
