"""
sources/overpass.py
====================
Client pour l'Overpass API (OpenStreetMap).

Construit des requêtes Overpass QL ciblées par ville (bounding box autour
d'un point + rayon) et par catégorie, exécute la requête avec gestion des
miroirs de secours et des erreurs, puis convertit chaque élément OSM
(node / way / relation "out center") en objet Prospect.

Aucune clé API n'est nécessaire : Overpass est un service public gratuit.
"""

from __future__ import annotations
import json
import time
from typing import Iterator

import requests

import config
from models import Prospect
from utils.logger import get_logger
from utils.http import build_session

logger = get_logger(__name__)

_session: requests.Session | None = None


def _get_session() -> requests.Session:
    global _session
    if _session is None:
        _session = build_session(max_retries=0)  # on gère nous-même les retries/miroirs
    return _session


def build_query(
    lat: float,
    lon: float,
    radius_m: int,
    osm_filters: list[tuple[str, str]],
    timeout: int = config.OVERPASS_TIMEOUT,
) -> str:
    """
    Construit une requête Overpass QL recherchant tous les tags demandés
    (node/way/relation) dans un rayon donné autour d'un point.
    """
    clauses = []
    for key, value in osm_filters:
        clauses.append(f'node["{key}"="{value}"](around:{radius_m},{lat},{lon});')
        clauses.append(f'way["{key}"="{value}"](around:{radius_m},{lat},{lon});')
        clauses.append(f'relation["{key}"="{value}"](around:{radius_m},{lat},{lon});')

    body = "\n  ".join(clauses)
    query = f"""
[out:json][timeout:{timeout}];
(
  {body}
);
out center tags;
""".strip()
    return query


def run_query(query: str) -> dict | None:
    """
    Exécute une requête Overpass QL en essayant successivement les miroirs
    configurés. Retourne None si tous échouent (le scraping doit continuer
    malgré tout, sans planter le programme).
    """
    session = _get_session()
    last_error = None

    for attempt in range(config.OVERPASS_MAX_RETRIES + 1):
        for endpoint in config.OVERPASS_ENDPOINTS:
            try:
                logger.debug("Requête Overpass sur %s (tentative %d)", endpoint, attempt + 1)
                time.sleep(config.OVERPASS_REQUEST_DELAY)
                response = session.post(
                    endpoint,
                    data={"data": query},
                    timeout=config.OVERPASS_TIMEOUT,
                )
                if response.status_code == 200:
                    return response.json()
                logger.warning(
                    "Overpass %s a répondu %s, essai du miroir suivant",
                    endpoint,
                    response.status_code,
                )
            except requests.exceptions.Timeout:
                logger.warning("Timeout Overpass sur %s", endpoint)
                last_error = "timeout"
            except (requests.exceptions.RequestException, json.JSONDecodeError) as exc:
                logger.warning("Erreur Overpass sur %s: %s", endpoint, exc)
                last_error = str(exc)

    logger.error("Toutes les tentatives Overpass ont échoué (dernière erreur: %s)", last_error)
    return None


def _tags_to_prospect(element: dict, category: str, city_hint: str | None) -> Prospect:
    """Convertit un élément OSM (avec ses tags) en objet Prospect."""
    tags = element.get("tags", {}) or {}

    # Coordonnées : nodes ont lat/lon directement, ways/relations ont "center"
    lat = element.get("lat") or (element.get("center") or {}).get("lat")
    lon = element.get("lon") or (element.get("center") or {}).get("lon")

    # Détermine la sous-catégorie à partir des tags présents
    subcat_value = None
    for key in ("tourism", "amenity"):
        if key in tags:
            subcat_value = tags[key]
            break

    subcategory = config.SUBCATEGORY_LABELS.get(subcat_value, subcat_value)

    website = tags.get("website") or tags.get("contact:website") or tags.get("url")
    phone_raw = tags.get("phone") or tags.get("contact:phone")
    email_raw = tags.get("email") or tags.get("contact:email")

    facebook = tags.get("contact:facebook") or tags.get("facebook")
    instagram = tags.get("contact:instagram") or tags.get("instagram")

    address_parts = [
        tags.get("addr:housenumber", ""),
        tags.get("addr:street", ""),
    ]
    address = " ".join(p for p in address_parts if p).strip() or None

    prospect = Prospect(
        business_name=tags.get("name") or tags.get("name:fr") or tags.get("brand"),
        category=category,
        subcategory=subcategory,
        osm_id=str(element.get("id")),
        osm_type=element.get("type"),
        source="OpenStreetMap/Overpass",
        address=address,
        house_number=tags.get("addr:housenumber"),
        street=tags.get("addr:street"),
        neighbourhood=tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
        city=tags.get("addr:city") or city_hint,
        municipality=tags.get("is_in:municipality"),
        region=tags.get("addr:state") or tags.get("is_in:region"),
        postcode=tags.get("addr:postcode"),
        country="Madagascar",
        latitude=lat,
        longitude=lon,
        phone_original=phone_raw,
        email=email_raw,
        website=website,
        facebook=facebook,
        instagram=instagram,
        opening_hours=tags.get("opening_hours"),
        description=tags.get("description"),
        cuisine=tags.get("cuisine"),
        stars=tags.get("stars"),
        rooms=tags.get("rooms"),
        source_url=f"https://www.openstreetmap.org/{element.get('type')}/{element.get('id')}",
    )
    return prospect


def search_city(
    city: str,
    lat: float,
    lon: float,
    categories: dict[str, list[tuple[str, str]]],
    radius_m: int = config.DEFAULT_SEARCH_RADIUS_M,
) -> Iterator[Prospect]:
    """
    Recherche tous les établissements des catégories demandées autour
    d'une ville. Une requête distincte est faite par catégorie afin de
    garder des requêtes Overpass raisonnablement petites et fiables.
    """
    for category, osm_filters in categories.items():
        query = build_query(lat, lon, radius_m, osm_filters)
        logger.info("Overpass: %s / %s (rayon %dm)", city, category, radius_m)
        result = run_query(query)
        if not result:
            logger.warning("Aucun résultat Overpass pour %s / %s", city, category)
            continue

        elements = result.get("elements", [])
        logger.info("  -> %d éléments bruts trouvés", len(elements))
        for element in elements:
            if not (element.get("tags") or {}).get("name"):
                continue  # on ignore les POI sans nom, inutilisables pour la prospection
            yield _tags_to_prospect(element, category, city_hint=city)


def search_bbox(
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
    categories: dict[str, list[tuple[str, str]]],
    city_hint: str | None = None,
) -> Iterator[Prospect]:
    """Recherche par bounding box explicite (utile pour une zone/région personnalisée)."""
    for category, osm_filters in categories.items():
        clauses = []
        for key, value in osm_filters:
            bbox = f"({min_lat},{min_lon},{max_lat},{max_lon})"
            clauses.append(f'node["{key}"="{value}"]{bbox};')
            clauses.append(f'way["{key}"="{value}"]{bbox};')
            clauses.append(f'relation["{key}"="{value}"]{bbox};')
        body = "\n  ".join(clauses)
        query = f"""
[out:json][timeout:{config.OVERPASS_TIMEOUT}];
(
  {body}
);
out center tags;
""".strip()

        logger.info("Overpass bbox: %s (%s)", category, city_hint or "zone personnalisée")
        result = run_query(query)
        if not result:
            continue
        for element in result.get("elements", []):
            if not (element.get("tags") or {}).get("name"):
                continue
            yield _tags_to_prospect(element, category, city_hint=city_hint)
