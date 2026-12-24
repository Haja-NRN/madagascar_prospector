# Madagascar Prospector

Outil Python de collecte de prospects professionnels à Madagascar (hôtellerie,
restauration, cafés, agences de voyage, tour-opérateurs, tourisme) à partir de
**sources publiques et gratuites**, en vue de la **prospection commerciale**.

---

## 1. Objectif

Constituer une base de données exportable (CSV / Excel) contenant, pour
chaque établissement trouvé :
- son identité et sa localisation,
- ses coordonnées de contact publiques (téléphone, email),
- son site web et ses réseaux sociaux,
- un score de qualité de données et un score de prospection.

Aucune donnée personnelle privée n'est collectée : uniquement des informations
professionnelles publiquement accessibles (OpenStreetMap + site web public de
l'entreprise).

---

## 2. Architecture

```
madagascar_prospector/
├── main.py                    # Point d'entrée CLI
├── config.py                  # Configuration centrale (villes, catégories, limites...)
├── models.py                  # Modèle de données Prospect
├── requirements.txt
├── sources/
│   └── overpass.py            # Client Overpass API (OpenStreetMap)
├── scrapers/
│   ├── website.py             # Crawler léger de sites web
│   ├── email_extractor.py     # Extraction d'emails
│   ├── phone_extractor.py     # Extraction/normalisation de téléphones malgaches
│   └── social_extractor.py    # Détection des réseaux sociaux
├── processing/
│   ├── cleaner.py             # Nettoyage + orchestration de l'enrichissement
│   ├── normalizer.py          # Normalisation de texte (noms, villes)
│   ├── deduplicator.py        # Déduplication multi-critères
│   └── scoring.py             # Scores de qualité et de prospection
├── exporters/
│   ├── csv_exporter.py
│   └── excel_exporter.py
├── utils/
│   ├── logger.py
│   └── http.py                # Session HTTP partagée (retries, délais, User-Agent)
├── data/
│   ├── raw/, processed/, output/
├── logs/
└── tests/
```

Flux de traitement : **SOURCE (Overpass) → NETTOYAGE → ENRICHISSEMENT (crawl
site web) → SCORING → DÉDUPLICATION → EXPORT (CSV/Excel)**.

---

## 3. Installation

### 3.1 Prérequis
Python 3.10 ou supérieur.

### 3.2 Création de l'environnement virtuel

```bash
python -m venv .venv
```

Activation :

- **Linux / macOS** :
  ```bash
  source .venv/bin/activate
  ```
- **Windows** :
  ```bash
  .venv\Scripts\activate
  ```

### 3.3 Installation des dépendances

```bash
pip install -r requirements.txt
```

---

## 4. Utilisation

### Mode test (recommandé en premier lancement)

```bash
python main.py --test
```

Récupère rapidement un petit échantillon (`MAX_TEST_RESULTS`, 20 par défaut)
pour vérifier que tout fonctionne avant une collecte complète.

### Collecte complète (toutes les villes, toutes les catégories)

```bash
python main.py
```

### Filtrer par catégorie

```bash
python main.py --category hotel
python main.py --category restaurant
python main.py --category tourism_services
```

### Filtrer par ville

```bash
python main.py --city Antananarivo
python main.py --city Antananarivo --category hotel
```

### Désactiver le crawling des sites web (collecte plus rapide, moins de données)

```bash
python main.py --no-websites
```

### Choisir le format d'export

```bash
python main.py --format csv
python main.py --format excel
python main.py --format both      # par défaut
```

### Reprendre après une interruption

```bash
python main.py --resume
```

### Aide complète

```bash
python main.py --help
```

---

## 5. Configuration (`config.py`)

Paramètres principaux modifiables :

| Paramètre | Rôle | Valeur par défaut |
|---|---|---|
| `CITIES` | Villes/zones couvertes | 24 villes touristiques |
| `CATEGORIES` | Tags OSM par catégorie | hôtel, restaurant, tourisme |
| `DEFAULT_SEARCH_RADIUS_M` | Rayon de recherche par ville | 15 000 m |
| `ENABLE_WEBSITE_CRAWLING` | Active/désactive le crawl de sites | `True` |
| `MAX_PAGES_PER_DOMAIN` | Pages max crawlées par site | 5 |
| `REQUEST_DELAY` | Délai entre requêtes HTTP | 1.0 s |
| `REQUEST_TIMEOUT` | Timeout HTTP | 15 s |
| `MAX_RETRIES` | Nombre de tentatives HTTP | 2 |
| `MAX_WORKERS` | Threads simultanés pour le crawl web | 3 |
| `MAX_TEST_RESULTS` | Limite en mode `--test` | 20 |
| `CHECKPOINT_EVERY_N` | Fréquence de sauvegarde intermédiaire | 50 |

Ajouter une ville : ajouter une entrée `"Nom": (latitude, longitude)` dans
`CITIES`. Ajouter une catégorie : ajouter une entrée dans `CATEGORIES` avec
la liste des tags OSM `(clé, valeur)` correspondants.

---

## 6. Fonctionnement d'Overpass

[Overpass API](https://overpass-api.de) est une interface de requêtage public
et gratuit sur les données OpenStreetMap — **aucune clé API requise**.

Pour chaque ville et chaque catégorie, une requête Overpass QL ciblée est
construite (recherche par rayon `around:` autour du centre de la ville) afin
d'éviter les requêtes globales trop lourdes qui échoueraient. Plusieurs
miroirs Overpass sont configurés (`OVERPASS_ENDPOINTS`) : en cas d'échec du
premier, les suivants sont automatiquement essayés. Un délai minimum est
respecté entre chaque requête (`OVERPASS_REQUEST_DELAY`).

---

## 7. Fonctionnement du crawler de sites web

Si un établissement possède un site web renseigné dans OSM, le crawler :

1. vérifie la disponibilité du site (`website_status`) ;
2. télécharge la page d'accueil ;
3. analyse les liens réellement présents sur la page (jamais d'URL devinée) ;
4. priorise les liens dont le texte/l'URL évoque un contact (`contact`,
   `about`, `reservation`, `booking`, etc.) ;
5. visite jusqu'à `MAX_PAGES_PER_DOMAIN` pages du même domaine ;
6. extrait les emails, téléphones et liens de réseaux sociaux trouvés.

Un cache mémoire/disque (`data/processed/website_cache.json`) évite de
crawler deux fois le même domaine pendant une exécution ou une reprise.

---

## 8. Structure des données exportées

Chaque ligne exportée contient (entre autres) :

- **Identité** : `business_name`, `category`, `subcategory`, `osm_id`, `osm_type`, `source`
- **Localisation** : `address`, `city`, `region`, `postcode`, `latitude`, `longitude`, ...
- **Contact** : `phone`, `phone_normalized` (format `+261XXXXXXXXX`), `email`, `additional_emails`
- **Internet** : `website`, `domain`, `booking_url`
- **Réseaux sociaux** : `facebook`, `instagram`, `whatsapp`, `youtube`, `tiktok`, `linkedin`
- **Commercial** : `opening_hours`, `description`, `cuisine`, `stars`, `rooms`
- **Métadonnées** : `date_collected`, `data_quality_score`, `prospecting_score`, `website_status`

Une cellule vide signifie que la donnée n'était pas disponible publiquement —
**aucune donnée n'est jamais inventée**.

---

## 9. Export CSV et Excel

- **CSV** (`data/output/prospects.csv`) : encodage `UTF-8 avec BOM`,
  compatible Excel (accents français/malgaches préservés).
- **Excel** (`data/output/prospects.xlsx`) :
  - feuille **Prospects** : en-tête stylé, filtres automatiques, première
    ligne figée, largeur de colonnes ajustée ;
  - feuille **Statistics** : total de prospects, répartition par catégorie,
    nombre avec téléphone/email/site/réseaux sociaux, scores moyens.

---

## 10. Limites connues

- Les données dépendent de la complétude d'OpenStreetMap à Madagascar : de
  nombreux établissements, notamment hors des grandes villes, peuvent être
  absents ou peu renseignés.
- Un établissement sans site web ne pourra pas être enrichi en email —
  seules les informations OSM et réseaux sociaux (si renseignés dans OSM)
  seront disponibles.
- Le score de prospection reflète uniquement la disponibilité de canaux de
  contact, pas la qualité commerciale réelle du prospect.
- Aucun contournement de CAPTCHA ou de protection anti-bot n'est effectué ;
  les sites protégés ne pourront pas être enrichis.

---

## 11. Bonnes pratiques de scraping respectées

- Délai minimum entre chaque requête HTTP (`REQUEST_DELAY`, `OVERPASS_REQUEST_DELAY`).
- Nombre de connexions simultanées volontairement limité (`MAX_WORKERS = 3`).
- User-Agent explicite et identifiable (`config.USER_AGENT`).
- Nombre de pages crawlées par domaine strictement borné (`MAX_PAGES_PER_DOMAIN`).
- Aucune tentative de contournement de CAPTCHA, login, ou protection anti-bot.
- Gestion défensive des erreurs réseau : une erreur sur un site n'interrompt
  jamais la collecte globale (voir `utils/http.py`).
- Cache de domaine pour éviter les requêtes redondantes.

## Respect de robots.txt et des conditions des sites

Le crawler ne vise que la page d'accueil et un nombre restreint de pages liées
publiquement. Il est recommandé, avant une collecte à grande échelle, de
vérifier ponctuellement le fichier `robots.txt` des sites les plus sollicités.
Le projet ne contient pas encore de vérificateur `robots.txt` automatique ;
si cela est nécessaire pour votre usage, il est recommandé d'ajouter la
librairie standard `urllib.robotparser` dans `scrapers/website.py` avant tout
crawl (amélioration facile à intégrer dans `check_website_status`).

---

## 12. Dépannage

| Problème | Cause probable | Solution |
|---|---|---|
| Aucun résultat retourné | Overpass indisponible ou réseau bloqué | Vérifier `logs/scraper.log`, réessayer plus tard (miroirs alternatifs testés automatiquement) |
| Beaucoup de `website_status = timeout` | Site lent ou hébergement instable | Normal pour certains petits sites, aucune action requise |
| Emails vides pour beaucoup d'établissements | Établissement sans site web, ou site ne publiant pas d'email visible | Comportement attendu : aucune donnée n'est inventée |
| Erreur `ModuleNotFoundError` | Dépendances non installées | `pip install -r requirements.txt` dans l'environnement virtuel activé |
| Excel ne s'ouvre pas correctement | Fichier partiellement écrit suite à une interruption | Relancer l'export, ou utiliser `--resume` |
| Collecte très longue | Beaucoup de villes/catégories + crawling web activé | Utiliser `--city`, `--category`, ou `--no-websites` pour réduire la portée |

---

## 13. Tests

```bash
python tests/test_normalizer.py
python tests/test_phone_extractor.py
python tests/test_email_extractor.py
python tests/test_deduplicator.py
```

(Compatibles également avec `pytest` si installé : `pytest tests/`)

---

## 14. Avertissement

Cet outil ne collecte que des informations professionnelles publiques dans un
but de prospection B2B. Il n'utilise ni Selenium/Playwright, ni contournement
de CAPTCHA, ni scraping de Google Maps. Il appartient à l'utilisateur de
respecter la réglementation applicable (notamment en matière de prospection
commerciale) dans sa juridiction.
