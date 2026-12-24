"""
processing/scoring.py
=======================
Calcul du score de qualité des données (data_quality_score) et du score
de prospection (prospecting_score), tous deux configurables via config.py.
Ces scores ne reposent QUE sur des données réellement présentes.
"""

from __future__ import annotations

import config
from models import Prospect


def compute_quality_score(prospect: Prospect) -> int:
    """Calcule un score de complétude des données, borné à QUALITY_SCORE_MAX."""
    weights = config.QUALITY_SCORE_WEIGHTS
    score = 0

    if prospect.business_name:
        score += weights.get("business_name", 0)
    if prospect.phone:
        score += weights.get("phone", 0)
    if prospect.email:
        score += weights.get("email", 0)
    if prospect.website:
        score += weights.get("website", 0)
    if prospect.address or prospect.street:
        score += weights.get("address", 0)
    if prospect.latitude and prospect.longitude:
        score += weights.get("coordinates", 0)
    if prospect.facebook:
        score += weights.get("facebook", 0)
    if prospect.instagram:
        score += weights.get("instagram", 0)

    return min(score, config.QUALITY_SCORE_MAX)


def quality_level(score: int) -> str:
    for threshold, label in config.QUALITY_LEVELS:
        if score >= threshold:
            return label
    return config.QUALITY_LEVELS[-1][1]


def compute_prospecting_score(prospect: Prospect) -> int:
    """
    Score reflétant l'intérêt commercial du prospect en fonction des canaux
    de contact réellement disponibles (pas de donnée inventée).
    """
    weights = config.PROSPECTING_SCORE_WEIGHTS
    score = 0

    if prospect.phone:
        score += weights.get("phone", 0)
    if prospect.email:
        score += weights.get("email", 0)
    if prospect.website and prospect.website_status == "active":
        score += weights.get("website", 0)
    elif prospect.website:
        score += weights.get("website", 0) // 2  # site présent mais statut incertain/indisponible
    if prospect.facebook:
        score += weights.get("facebook", 0)
    if prospect.instagram:
        score += weights.get("instagram", 0)
    if prospect.whatsapp:
        score += weights.get("whatsapp", 0)

    return min(score, config.PROSPECTING_SCORE_MAX)


def score_prospect(prospect: Prospect) -> Prospect:
    prospect.data_quality_score = compute_quality_score(prospect)
    prospect.quality_level = quality_level(prospect.data_quality_score)
    prospect.prospecting_score = compute_prospecting_score(prospect)
    return prospect
