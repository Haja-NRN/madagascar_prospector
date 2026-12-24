"""
processing/cleaner.py
=======================
Nettoyage des champs bruts issus d'OSM et enrichissement optionnel
via le crawling du site web de l'établissement (email, téléphone,
réseaux sociaux, statut du site).
"""

from __future__ import annotations

import config
from models import Prospect
from processing.normalizer import clean_whitespace, normalize_name
from scrapers.phone_extractor import normalize_phone, merge_phones, extract_phones
from scrapers.email_extractor import merge_emails
from scrapers.website import clean_url, extract_domain, crawl_website
from utils.logger import get_logger

logger = get_logger(__name__)


def clean_prospect(prospect: Prospect) -> Prospect:
    """Nettoie les champs texte de base et normalise le téléphone OSM."""
    prospect.business_name = clean_whitespace(prospect.business_name)
    prospect.address = clean_whitespace(prospect.address)
    prospect.description = clean_whitespace(prospect.description)
    prospect.city = clean_whitespace(prospect.city)

    if prospect.phone_original:
        # Le champ OSM peut contenir plusieurs numéros séparés par ; ou ,
        candidates = extract_phones(prospect.phone_original)
        if not candidates:
            single = normalize_phone(prospect.phone_original)
            candidates = [single] if single else []
        prospect.phone, additional = merge_phones(None, candidates)
        prospect.additional_phones = additional

    if prospect.website:
        cleaned = clean_url(prospect.website)
        prospect.website = cleaned
        prospect.domain = extract_domain(cleaned)

    prospect._normalized_name = normalize_name(prospect.business_name)

    return prospect


def enrich_with_website(prospect: Prospect) -> Prospect:
    """
    Si un site web est disponible et que le crawling est activé, visite le site
    pour compléter email / téléphone / réseaux sociaux / statut du site.
    N'écrase jamais une donnée déjà connue de façon fiable (OSM), fusionne à la place.
    """
    if not prospect.website or not config.ENABLE_WEBSITE_CRAWLING:
        prospect.website_status = "unknown" if prospect.website is None else prospect.website_status
        _finalize_flags(prospect)
        return prospect

    try:
        result = crawl_website(prospect.website)
    except Exception as exc:  # ne doit jamais interrompre le pipeline global
        logger.error("Erreur inattendue en crawlant %s: %s", prospect.website, exc)
        _finalize_flags(prospect)
        return prospect

    prospect.website_status = result.website_status

    prospect.email, additional_emails = merge_emails(prospect.email, result.emails)
    prospect.additional_emails = additional_emails

    existing_phones = [prospect.phone] if prospect.phone else []
    if prospect.additional_phones:
        existing_phones.extend(prospect.additional_phones.split("; "))
    merged_primary, merged_additional = merge_phones(
        existing_phones[0] if existing_phones else None,
        (existing_phones[1:] if len(existing_phones) > 1 else []) + result.phones,
    )
    prospect.phone = merged_primary
    prospect.additional_phones = merged_additional

    for network in ("facebook", "instagram", "whatsapp", "youtube", "tiktok", "linkedin"):
        current = getattr(prospect, network)
        found = result.social.get(network)
        if not current and found:
            setattr(prospect, network, found)

    _finalize_flags(prospect)
    return prospect


def _finalize_flags(prospect: Prospect) -> None:
    prospect.email_found = bool(prospect.email)
    prospect.phone_found = bool(prospect.phone)
