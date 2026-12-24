"""
config.py
=========
Configuration centrale du projet Madagascar Prospector.

Toutes les valeurs modifiables (villes, catégories, timeouts, limites...)
sont regroupées ici pour éviter de "hardcoder" des paramètres dans le code métier.
"""

from __future__ import annotations
from pathlib import Path

# --------------------------------------------------------------------------
# CHEMINS
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = DATA_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

for _d in (RAW_DIR, PROCESSED_DIR, OUTPUT_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

CHECKPOINT_FILE = PROCESSED_DIR / "prospects_checkpoint.csv"
CACHE_FILE = PROCESSED_DIR / "website_cache.json"
LOG_FILE = LOGS_DIR / "scraper.log"

CSV_OUTPUT_FILE = OUTPUT_DIR / "prospects.csv"
EXCEL_OUTPUT_FILE = OUTPUT_DIR / "prospects.xlsx"

# --------------------------------------------------------------------------
# OVERPASS API
# --------------------------------------------------------------------------
# Miroirs publics gratuits de l'API Overpass (aucune clé requise).
# Le premier de la liste est utilisé en priorité ; en cas d'échec/timeout,
# les suivants sont essayés automatiquement.
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.openstreetmap.ru/api/interpreter",
]

OVERPASS_TIMEOUT = 90          # secondes, les requêtes Overpass peuvent être longues
OVERPASS_REQUEST_DELAY = 2.0   # délai minimum entre deux requêtes Overpass (politesse)
OVERPASS_MAX_RETRIES = 2

# Rayon de recherche par défaut autour du centre d'une ville (mètres)
DEFAULT_SEARCH_RADIUS_M = 15000

# --------------------------------------------------------------------------
# CATÉGORIES OSM
# --------------------------------------------------------------------------
# Structure : catégorie logique -> liste de (clé_osm, valeur_osm)
CATEGORIES: dict[str, list[tuple[str, str]]] = {
    "hotel": [
        ("tourism", "hotel"),
        ("tourism", "hostel"),
        ("tourism", "guest_house"),
        ("tourism", "motel"),
        ("tourism", "chalet"),
        ("tourism", "apartment"),
        ("tourism", "resort"),
    ],
    "restaurant": [
        ("amenity", "restaurant"),
        ("amenity", "cafe"),
        ("amenity", "fast_food"),
        ("amenity", "bar"),
    ],
    "tourism_services": [
        ("tourism", "travel_agency"),
        ("tourism", "tour_operator"),
        ("tourism", "information"),
    ],
}

# Sous-catégorie lisible à partir de la valeur OSM brute
SUBCATEGORY_LABELS = {
    "hotel": "Hôtel",
    "hostel": "Auberge / Hostel",
    "guest_house": "Guest House",
    "motel": "Motel",
    "chalet": "Chalet",
    "apartment": "Appartement touristique",
    "resort": "Resort",
    "restaurant": "Restaurant",
    "cafe": "Café",
    "fast_food": "Fast-food",
    "bar": "Bar",
    "travel_agency": "Agence de voyage",
    "tour_operator": "Tour-opérateur",
    "information": "Information touristique",
}

# --------------------------------------------------------------------------
# VILLES / ZONES TOURISTIQUES (nom -> (latitude, longitude))
# Liste non exhaustive : d'autres villes peuvent être ajoutées librement.
# --------------------------------------------------------------------------
CITIES: dict[str, tuple[float, float]] = {
    "Antananarivo": (-18.8792, 47.5079),
    "Antsirabe": (-19.8667, 47.0333),
    "Toamasina": (-18.1492, 49.4023),
    "Mahajanga": (-15.7167, 46.3167),
    "Toliara": (-23.3500, 43.6667),
    "Fianarantsoa": (-21.4536, 47.0854),
    "Antsiranana": (-12.2787, 49.2917),   # Diego Suarez
    "Morondava": (-20.2833, 44.3167),
    "Nosy Be": (-13.3333, 48.2667),
    "Sainte-Marie": (-17.0833, 49.8167),
    "Ranomafana": (-21.2500, 47.4167),
    "Isalo": (-22.5833, 45.3167),
    "Fort-Dauphin": (-25.0333, 46.9833),  # Taolagnaro
    "Manakara": (-22.1333, 48.0167),
    "Ambositra": (-20.5333, 47.2500),
    "Miandrivazo": (-19.5167, 45.4667),
    "Andasibe": (-18.9333, 48.4167),
    "Fenerive Est": (-17.3833, 49.4167),
    "Mananjary": (-21.2167, 48.3333),
    "Ambatondrazaka": (-17.8333, 48.4167),
    "Antalaha": (-14.9000, 50.2833),
    "Sambava": (-14.2667, 50.1667),
    "Ihosy": (-22.4000, 46.1167),
    "Tsiroanomandidy": (-18.7667, 46.0333),
}

# --------------------------------------------------------------------------
# CRAWLING DE SITES WEB
# --------------------------------------------------------------------------
ENABLE_WEBSITE_CRAWLING = True
MAX_PAGES_PER_DOMAIN = 5
REQUEST_DELAY = 1.0
REQUEST_TIMEOUT = 15
MAX_RETRIES = 2
MAX_WORKERS = 3

# Plafond de temps TOTAL (wall-clock) pour une requête HTTP unique, même si le
# serveur continue d'envoyer des données lentement (voir utils/http.safe_get).
MAX_TOTAL_REQUEST_SECONDS = 20

# Plafond de temps TOTAL pour le crawl complet d'un domaine (toutes pages
# confondues). Protège contre un domaine dont plusieurs pages sont lentes.
MAX_DOMAIN_CRAWL_SECONDS = 60

# Timeout appliqué à l'attente du résultat d'un thread d'enrichissement dans
# le pool. Si dépassé, on abandonne l'attente pour ce prospect (le thread
# continue en arrière-plan mais ne bloque plus le programme) et on log une alerte.
FUTURE_RESULT_TIMEOUT = 90
USER_AGENT = "MadagascarProspectorBot/1.0 (+contact: prospection-recherche; usage non-commercial de collecte de donnees publiques)"

# Mots-clés utilisés pour prioriser les liens internes à crawler
# (le crawler ne visite QUE des liens réellement trouvés sur les pages,
# ces mots-clés servent uniquement à les classer par pertinence)
CONTACT_KEYWORDS = [
    "contact", "contact-us", "about", "about-us", "a-propos",
    "reservation", "reservations", "booking", "book-now",
    "nous-contacter", "coordonnees",
]

# --------------------------------------------------------------------------
# CACHE
# --------------------------------------------------------------------------
ENABLE_DOMAIN_CACHE = True

# --------------------------------------------------------------------------
# CHECKPOINT / REPRISE
# --------------------------------------------------------------------------
CHECKPOINT_EVERY_N = 50  # sauvegarde intermédiaire tous les N établissements traités

# --------------------------------------------------------------------------
# MODE TEST
# --------------------------------------------------------------------------
MAX_TEST_RESULTS = 20

# --------------------------------------------------------------------------
# EXPORT
# --------------------------------------------------------------------------
EXPORT_CSV = True
EXPORT_EXCEL = True

# --------------------------------------------------------------------------
# SCORING (configurable)
# --------------------------------------------------------------------------
QUALITY_SCORE_WEIGHTS = {
    "business_name": 20,
    "phone": 15,
    "email": 20,
    "website": 15,
    "address": 10,
    "coordinates": 10,
    "facebook": 5,
    "instagram": 5,
}
QUALITY_SCORE_MAX = 100

QUALITY_LEVELS = [
    (90, "Excellent"),
    (70, "Très bon"),
    (50, "Moyen"),
    (0, "Faible"),
]

# Poids du score de prospection (indépendant du score de qualité de la donnée,
# reflète l'intérêt commercial du prospect en fonction des canaux de contact
# réellement disponibles).
PROSPECTING_SCORE_WEIGHTS = {
    "phone": 25,
    "email": 30,
    "website": 20,
    "facebook": 10,
    "instagram": 5,
    "whatsapp": 10,
}
PROSPECTING_SCORE_MAX = 100

# --------------------------------------------------------------------------
# DÉDUPLICATION
# --------------------------------------------------------------------------
DEDUP_GEO_DISTANCE_METERS = 60  # distance max pour considérer une proximité géographique
