"""
scrapers/social_extractor.py
==============================
Détection des liens vers les réseaux sociaux à partir des liens <a href="...">
d'une page HTML. Aucun contournement de protection : on se contente de lire
les liens publics présents sur le site.
"""

from __future__ import annotations
import re
from urllib.parse import urlparse

_PATTERNS = {
    "facebook": re.compile(r"(facebook\.com|fb\.me|fb\.com)", re.IGNORECASE),
    "instagram": re.compile(r"instagram\.com", re.IGNORECASE),
    "whatsapp": re.compile(r"(wa\.me|api\.whatsapp\.com|whatsapp\.com/send)", re.IGNORECASE),
    "youtube": re.compile(r"(youtube\.com|youtu\.be)", re.IGNORECASE),
    "tiktok": re.compile(r"tiktok\.com", re.IGNORECASE),
    "linkedin": re.compile(r"linkedin\.com", re.IGNORECASE),
}

# Liens génériques de partage/boutons qui ne pointent pas vers la page de
# l'entreprise elle-même (à ignorer pour éviter les faux positifs).
_SHARE_BUTTON_HINTS = ("sharer.php", "share?", "intent/tweet", "/dialog/")


def _is_share_button(url: str) -> bool:
    return any(hint in url for hint in _SHARE_BUTTON_HINTS)


def extract_social_links(links: list[str]) -> dict[str, str | None]:
    """
    Reçoit une liste d'URLs (extraites des <a href> d'une page) et retourne
    un dict {reseau: url} pour chaque réseau détecté (premier lien pertinent
    trouvé, boutons de partage génériques ignorés).
    """
    result: dict[str, str | None] = {key: None for key in _PATTERNS}

    for url in links:
        if not url or _is_share_button(url):
            continue
        for network, pattern in _PATTERNS.items():
            if result[network] is None and pattern.search(url):
                result[network] = _clean_url(url)

    return result


def _clean_url(url: str) -> str:
    """Nettoyage léger : retire les paramètres de tracking superflus les plus courants."""
    parsed = urlparse(url)
    clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    return clean.rstrip("/")
