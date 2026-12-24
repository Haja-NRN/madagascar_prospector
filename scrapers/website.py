"""
scrapers/website.py
=====================
Crawler léger d'un site web d'entreprise.

Règles respectées :
  - on ne visite JAMAIS une URL devinée (type /contact) sans qu'elle ait été
    trouvée comme lien réel sur une page déjà visitée ;
  - on limite le nombre de pages visitées par domaine (MAX_PAGES_PER_DOMAIN) ;
  - on respecte un délai entre requêtes (utils.http.polite_delay) ;
  - toute erreur réseau est absorbée et journalisée, sans jamais arrêter le
    scraping global.
"""

from __future__ import annotations
import json
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

import config
from utils.logger import get_logger
from utils.http import build_session, safe_get, safe_head
from scrapers.email_extractor import extract_emails
from scrapers.phone_extractor import extract_phones
from scrapers.social_extractor import extract_social_links

logger = get_logger(__name__)

_domain_cache: dict[str, "CrawlResult"] = {}
_cache_loaded = False


@dataclass
class CrawlResult:
    website_status: str = "unknown"
    emails: list[str] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    social: dict[str, str | None] = field(default_factory=dict)
    pages_crawled: int = 0


def clean_url(raw_url: str | None) -> str | None:
    """Nettoie/normalise une URL de site web (ajout du schéma si absent)."""
    if not raw_url:
        return None
    url = raw_url.strip()
    if not url:
        return None
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/") or f"{parsed.scheme}://{parsed.netloc}"


def extract_domain(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    return domain or None


def _load_cache() -> None:
    global _cache_loaded
    if _cache_loaded or not config.ENABLE_DOMAIN_CACHE:
        return
    _cache_loaded = True
    if config.CACHE_FILE.exists():
        try:
            with open(config.CACHE_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
            for domain, data in raw.items():
                _domain_cache[domain] = CrawlResult(
                    website_status=data.get("website_status", "unknown"),
                    emails=data.get("emails", []),
                    phones=data.get("phones", []),
                    social=data.get("social", {}),
                    pages_crawled=data.get("pages_crawled", 0),
                )
            logger.info("Cache de domaines chargé (%d entrées)", len(_domain_cache))
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Impossible de charger le cache: %s", exc)


def save_cache() -> None:
    if not config.ENABLE_DOMAIN_CACHE:
        return
    try:
        serializable = {
            domain: {
                "website_status": r.website_status,
                "emails": r.emails,
                "phones": r.phones,
                "social": r.social,
                "pages_crawled": r.pages_crawled,
            }
            for domain, r in _domain_cache.items()
        }
        with open(config.CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2)
    except OSError as exc:
        logger.warning("Impossible de sauvegarder le cache: %s", exc)


def check_website_status(url: str) -> str:
    """Vérifie légèrement la disponibilité d'un site (HEAD, fallback GET)."""
    session = build_session()
    response = safe_head(session, url)

    if response is None:
        # Certains serveurs bloquent HEAD : on retente en GET léger
        response = safe_get(session, url)

    if response is None:
        return "timeout"

    if response.status_code == 200:
        final_domain = extract_domain(response.url)
        original_domain = extract_domain(url)
        if final_domain and original_domain and final_domain != original_domain:
            return "redirected"
        return "active"
    if response.status_code in (301, 302, 307, 308):
        return "redirected"
    if response.status_code in (403, 404, 410):
        return "unavailable"
    if response.status_code >= 500:
        return "unavailable"
    return "unknown"


def _score_link(url: str) -> int:
    """Score de priorité d'un lien interne pour le crawl (plus haut = plus prioritaire)."""
    lowered = url.lower()
    for i, keyword in enumerate(config.CONTACT_KEYWORDS):
        if keyword in lowered:
            return len(config.CONTACT_KEYWORDS) - i
    return 0


def crawl_website(url: str) -> CrawlResult:
    """
    Crawle un site web (page d'accueil + pages internes les plus pertinentes
    trouvées via les liens réels de la page d'accueil), jusqu'à
    MAX_PAGES_PER_DOMAIN pages, et en extrait emails / téléphones / réseaux sociaux.
    """
    _load_cache()

    domain = extract_domain(url)
    if domain and domain in _domain_cache:
        logger.debug("Cache hit pour %s", domain)
        return _domain_cache[domain]

    result = CrawlResult()
    result.website_status = check_website_status(url)

    if result.website_status in ("unavailable", "timeout", "invalid"):
        if domain:
            _domain_cache[domain] = result
        return result

    if not config.ENABLE_WEBSITE_CRAWLING:
        if domain:
            _domain_cache[domain] = result
        return result

    session = build_session()
    visited: set[str] = set()
    to_visit: list[str] = [url]
    all_emails: list[str] = []
    all_phones: list[str] = []
    social_accumulated: dict[str, str | None] = {}
    crawl_start = time.monotonic()

    while to_visit and len(visited) < config.MAX_PAGES_PER_DOMAIN:
        if time.monotonic() - crawl_start > config.MAX_DOMAIN_CRAWL_SECONDS:
            logger.warning(
                "Temps max de crawl dépassé pour le domaine %s (%.0fs), arrêt anticipé",
                domain, config.MAX_DOMAIN_CRAWL_SECONDS,
            )
            break

        current = to_visit.pop(0)
        if current in visited:
            continue
        visited.add(current)

        response = safe_get(session, current)
        if response is None or response.status_code != 200:
            continue

        content_type = response.headers.get("Content-Type", "")
        if "text/html" not in content_type and content_type:
            continue

        html = response.text
        result.pages_crawled += 1

        all_emails.extend(extract_emails(html))
        all_phones.extend(extract_phones(html))

        soup = BeautifulSoup(html, "html.parser")

        # Réseaux sociaux depuis les vrais liens de la page
        raw_links = [a.get("href", "") for a in soup.find_all("a", href=True)]
        page_social = extract_social_links(raw_links)
        for network, link in page_social.items():
            if link and not social_accumulated.get(network):
                social_accumulated[network] = link

        # Découverte de nouveaux liens internes réels (jamais devinés)
        if len(visited) < config.MAX_PAGES_PER_DOMAIN:
            candidates = []
            for href in raw_links:
                if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
                    continue
                absolute = urljoin(current, href)
                if extract_domain(absolute) != domain:
                    continue  # on reste sur le même domaine
                absolute = absolute.split("#")[0]
                if absolute not in visited and absolute not in to_visit:
                    candidates.append(absolute)

            candidates.sort(key=_score_link, reverse=True)
            for c in candidates:
                if len(to_visit) + len(visited) >= config.MAX_PAGES_PER_DOMAIN:
                    break
                to_visit.append(c)

    # Dédoublonnage en conservant l'ordre
    result.emails = list(dict.fromkeys(all_emails))
    result.phones = list(dict.fromkeys(all_phones))
    result.social = social_accumulated

    if domain:
        _domain_cache[domain] = result

    return result
