"""
processing/deduplicator.py
============================
Déduplication multi-critères des prospects.

Deux prospects sont considérés comme doublons si l'UN des critères forts
suivants correspond :
  1. même osm_id + osm_type
  2. même téléphone normalisé
  3. même domaine de site web
  4. même nom normalisé + même ville

Un critère plus faible (proximité géographique) n'est utilisé QU'EN COMPLÉMENT
d'une similarité de nom suffisante, afin de ne jamais fusionner deux commerces
différents simplement parce qu'ils sont voisins.
"""

from __future__ import annotations
from difflib import SequenceMatcher
from math import radians, sin, cos, sqrt, atan2

import config
from models import Prospect
from processing.normalizer import normalize_city
from utils.logger import get_logger

logger = get_logger(__name__)


def _haversine_m(lat1, lon1, lat2, lon2) -> float:
    R = 6371000
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlambda / 2) ** 2
    return 2 * R * atan2(sqrt(a), sqrt(1 - a))


def _name_similarity(a: str | None, b: str | None) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _is_more_complete(a: Prospect, b: Prospect) -> bool:
    """Retourne True si `a` a un score de qualité de données supérieur ou égal à `b`."""
    return a.data_quality_score >= b.data_quality_score


def _merge_into(keep: Prospect, discard: Prospect) -> Prospect:
    """Fusionne les champs manquants de `discard` dans `keep` (sans écraser l'existant)."""
    for field_name in keep.__dataclass_fields__:
        if field_name.startswith("_"):
            continue
        keep_value = getattr(keep, field_name)
        discard_value = getattr(discard, field_name)
        if keep_value in (None, "", 0, False) and discard_value not in (None, "", 0, False):
            setattr(keep, field_name, discard_value)
    return keep


def deduplicate(prospects: list[Prospect]) -> tuple[list[Prospect], int]:
    """
    Déduplique une liste de prospects.
    Retourne (liste_dédupliquée, nombre_de_doublons_supprimés).
    """
    kept: list[Prospect] = []

    index_osm: dict[tuple, int] = {}
    index_phone: dict[str, int] = {}
    index_domain: dict[str, int] = {}
    index_name_city: dict[tuple, int] = {}

    duplicates_removed = 0

    for prospect in prospects:
        match_idx: int | None = None

        # 1. osm_id + osm_type
        if prospect.osm_id and prospect.osm_type:
            key = (prospect.osm_type, prospect.osm_id)
            if key in index_osm:
                match_idx = index_osm[key]

        # 2. téléphone normalisé
        if match_idx is None and prospect.phone:
            if prospect.phone in index_phone:
                match_idx = index_phone[prospect.phone]

        # 3. domaine du site web
        if match_idx is None and prospect.domain:
            if prospect.domain in index_domain:
                match_idx = index_domain[prospect.domain]

        # 4. nom normalisé + ville
        if match_idx is None and prospect._normalized_name and prospect.city:
            key = (prospect._normalized_name, normalize_city(prospect.city))
            if key in index_name_city:
                match_idx = index_name_city[key]

        # 5. proximité géographique + similarité de nom (signal complémentaire uniquement)
        if match_idx is None and prospect.latitude and prospect.longitude and prospect._normalized_name:
            for i, existing in enumerate(kept):
                if not (existing.latitude and existing.longitude and existing._normalized_name):
                    continue
                distance = _haversine_m(
                    prospect.latitude, prospect.longitude,
                    existing.latitude, existing.longitude,
                )
                if distance <= config.DEDUP_GEO_DISTANCE_METERS:
                    similarity = _name_similarity(prospect._normalized_name, existing._normalized_name)
                    if similarity >= 0.8:
                        match_idx = i
                        break

        if match_idx is not None:
            duplicates_removed += 1
            existing = kept[match_idx]
            if _is_more_complete(prospect, existing):
                merged = _merge_into(prospect, existing)
                kept[match_idx] = merged
            else:
                kept[match_idx] = _merge_into(existing, prospect)
            continue

        kept.append(prospect)
        idx = len(kept) - 1
        if prospect.osm_id and prospect.osm_type:
            index_osm[(prospect.osm_type, prospect.osm_id)] = idx
        if prospect.phone:
            index_phone[prospect.phone] = idx
        if prospect.domain:
            index_domain[prospect.domain] = idx
        if prospect._normalized_name and prospect.city:
            index_name_city[(prospect._normalized_name, normalize_city(prospect.city))] = idx

    logger.info("Déduplication : %d doublons supprimés (%d -> %d)",
                duplicates_removed, len(prospects), len(kept))
    return kept, duplicates_removed
