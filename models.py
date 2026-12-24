"""
models.py
=========
Modèle de données central : Prospect.

Un objet Prospect représente un établissement (hôtel, restaurant, agence...)
avec tous les champs demandés dans le cahier des charges. Toute donnée
non disponible reste à None (jamais de valeur inventée).
"""

from __future__ import annotations
from dataclasses import dataclass, field, fields
from datetime import datetime, timezone


@dataclass
class Prospect:
    # --- Identité ---
    business_name: str | None = None
    category: str | None = None
    subcategory: str | None = None
    osm_id: str | None = None
    osm_type: str | None = None
    source: str = "OpenStreetMap/Overpass"

    # --- Localisation ---
    address: str | None = None
    house_number: str | None = None
    street: str | None = None
    neighbourhood: str | None = None
    city: str | None = None
    municipality: str | None = None
    region: str | None = None
    postcode: str | None = None
    country: str | None = "Madagascar"
    latitude: float | None = None
    longitude: float | None = None

    # --- Contact ---
    phone: str | None = None
    phone_normalized: str | None = None
    phone_original: str | None = None
    additional_phones: str | None = None  # liste jointe par "; "
    email: str | None = None
    additional_emails: str | None = None  # liste jointe par "; "

    # --- Internet ---
    website: str | None = None
    domain: str | None = None
    booking_url: str | None = None

    # --- Réseaux sociaux ---
    facebook: str | None = None
    instagram: str | None = None
    whatsapp: str | None = None
    youtube: str | None = None
    tiktok: str | None = None
    linkedin: str | None = None

    # --- Informations commerciales ---
    opening_hours: str | None = None
    description: str | None = None
    cuisine: str | None = None
    stars: str | None = None
    rooms: str | None = None
    reservation_info: str | None = None

    # --- Métadonnées ---
    source_url: str | None = None
    date_collected: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_updated: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    data_quality_score: int = 0
    quality_level: str | None = None
    prospecting_score: int = 0
    website_status: str | None = None
    email_found: bool = False
    phone_found: bool = False

    # Champ interne, non exporté : nom normalisé utilisé pour la déduplication
    _normalized_name: str | None = field(default=None, repr=False, compare=False)

    def to_dict(self) -> dict:
        """Retourne un dict exportable (exclut les champs internes préfixés par _)."""
        return {
            f.name: getattr(self, f.name)
            for f in fields(self)
            if not f.name.startswith("_")
        }

    @staticmethod
    def export_columns() -> list[str]:
        """Ordre des colonnes pour l'export CSV/Excel."""
        return [f.name for f in fields(Prospect) if not f.name.startswith("_")]
