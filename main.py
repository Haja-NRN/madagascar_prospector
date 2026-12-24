#!/usr/bin/env python3
"""
main.py
=======
Point d'entrée CLI de Madagascar Prospector.

Exemples d'utilisation :
    python main.py --test
    python main.py --category hotel
    python main.py --city Antananarivo
    python main.py --city Antananarivo --category hotel
    python main.py --no-websites
    python main.py --format csv
    python main.py --format excel
    python main.py --format both
    python main.py --resume
"""

from __future__ import annotations
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait as futures_wait, FIRST_COMPLETED

import pandas as pd
from tqdm import tqdm

import config
from models import Prospect
from sources import overpass
from processing.cleaner import clean_prospect, enrich_with_website
from processing.scoring import score_prospect
from processing.deduplicator import deduplicate
from processing.normalizer import normalize_name
from exporters.csv_exporter import export_csv
from exporters.excel_exporter import export_excel
from scrapers.website import save_cache
from utils.logger import get_logger

logger = get_logger(__name__)


# --------------------------------------------------------------------------
# ARGUMENTS CLI
# --------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="madagascar_prospector",
        description=(
            "Collecte de prospects professionnels (hôtellerie, restauration, "
            "tourisme) à Madagascar à partir de données publiques OpenStreetMap."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--category", choices=list(config.CATEGORIES.keys()), default=None,
        help="Limiter la collecte à une catégorie (hotel, restaurant, tourism_services).",
    )
    parser.add_argument(
        "--city", default=None,
        help="Limiter la collecte à une ville précise (voir config.CITIES pour la liste).",
    )
    parser.add_argument(
        "--no-websites", action="store_true",
        help="Désactive le crawling des sites web (email/téléphone/réseaux sociaux non enrichis).",
    )
    parser.add_argument(
        "--format", choices=["csv", "excel", "both"], default="both",
        help="Format(s) d'export.",
    )
    parser.add_argument(
        "--test", action="store_true",
        help=f"Mode test : limite la collecte à {config.MAX_TEST_RESULTS} établissements.",
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="Reprend une collecte interrompue à partir du checkpoint existant.",
    )
    parser.add_argument(
        "--radius", type=int, default=config.DEFAULT_SEARCH_RADIUS_M,
        help="Rayon de recherche (en mètres) autour de chaque ville.",
    )
    return parser.parse_args(argv)


# --------------------------------------------------------------------------
# CHECKPOINT
# --------------------------------------------------------------------------
def load_checkpoint() -> dict[str, Prospect]:
    """Charge le checkpoint existant, indexé par osm_id."""
    if not config.CHECKPOINT_FILE.exists():
        return {}
    try:
        df = pd.read_csv(config.CHECKPOINT_FILE, dtype=str, keep_default_na=False)
    except Exception as exc:
        logger.warning("Impossible de lire le checkpoint: %s", exc)
        return {}

    checkpoint: dict[str, Prospect] = {}
    valid_fields = set(Prospect.__dataclass_fields__.keys())
    for _, row in df.iterrows():
        data = {k: (v if v != "" else None) for k, v in row.to_dict().items() if k in valid_fields}
        for numeric_field in ("latitude", "longitude"):
            if data.get(numeric_field):
                try:
                    data[numeric_field] = float(data[numeric_field])
                except ValueError:
                    data[numeric_field] = None
        for int_field in ("data_quality_score", "prospecting_score"):
            if data.get(int_field):
                try:
                    data[int_field] = int(float(data[int_field]))
                except ValueError:
                    data[int_field] = 0
        for bool_field in ("email_found", "phone_found"):
            data[bool_field] = str(data.get(bool_field)).lower() == "true"
        prospect = Prospect(**data)
        prospect._normalized_name = normalize_name(prospect.business_name)
        if prospect.osm_id:
            checkpoint[prospect.osm_id] = prospect

    logger.info("Checkpoint chargé : %d prospects déjà traités", len(checkpoint))
    return checkpoint


def save_checkpoint(prospects: list[Prospect]) -> None:
    columns = Prospect.export_columns()
    rows = [p.to_dict() for p in prospects]
    df = pd.DataFrame(rows, columns=columns)
    config.CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.CHECKPOINT_FILE, index=False, encoding="utf-8-sig")


# --------------------------------------------------------------------------
# COLLECTE
# --------------------------------------------------------------------------
def collect_raw_prospects(
    cities: dict[str, tuple[float, float]],
    categories: dict[str, list[tuple[str, str]]],
    radius_m: int,
    max_results: int | None,
) -> list[Prospect]:
    """Interroge Overpass ville par ville et catégorie par catégorie."""
    collected: list[Prospect] = []

    for city, (lat, lon) in tqdm(cities.items(), desc="Villes", unit="ville"):
        for prospect in overpass.search_city(city, lat, lon, categories, radius_m=radius_m):
            collected.append(clean_prospect(prospect))
            if max_results and len(collected) >= max_results:
                logger.info("Limite mode test atteinte (%d résultats)", max_results)
                return collected
    return collected


# --------------------------------------------------------------------------
# ENRICHISSEMENT (crawling des sites web, en parallèle limité)
# --------------------------------------------------------------------------
def enrich_prospects(
    prospects: list[Prospect],
    already_done: dict[str, Prospect],
    enable_websites: bool,
) -> list[Prospect]:
    if not enable_websites:
        for p in prospects:
            p = score_prospect(p)
        return prospects

    to_enrich: list[int] = []
    for i, p in enumerate(prospects):
        if p.osm_id and p.osm_id in already_done:
            prospects[i] = already_done[p.osm_id]
        else:
            to_enrich.append(i)

    processed_since_checkpoint = 0

    # ThreadPoolExecutor n'est PAS fermé via un "with" ici : un "with" attend
    # (executor.shutdown(wait=True)) que TOUS les threads soumis se terminent,
    # y compris ceux qu'on choisit d'abandonner ci-dessous. On gère donc
    # l'arrêt manuellement pour ne jamais rester bloqué à cause d'un site
    # individuel anormalement lent.
    executor = ThreadPoolExecutor(max_workers=config.MAX_WORKERS)
    try:
        future_to_index = {
            executor.submit(enrich_with_website, prospects[i]): i for i in to_enrich
        }
        start_times = {f: time.monotonic() for f in future_to_index}
        pending = set(future_to_index.keys())
        progress = tqdm(total=len(future_to_index), desc="Enrichissement sites web", unit="site")

        def _finalize(future, idx: int, timed_out: bool) -> None:
            nonlocal processed_since_checkpoint
            if timed_out:
                logger.warning(
                    "Abandon de l'attente pour '%s' après %ds : site anormalement lent, "
                    "on continue sans bloquer le reste de la collecte.",
                    prospects[idx].business_name or prospects[idx].website,
                    config.FUTURE_RESULT_TIMEOUT,
                )
                prospects[idx].website_status = "timeout"
            else:
                try:
                    prospects[idx] = future.result()
                except Exception as exc:
                    logger.error("Erreur d'enrichissement pour l'index %d: %s", idx, exc)
            score_prospect(prospects[idx])
            progress.update(1)

            processed_since_checkpoint += 1
            if processed_since_checkpoint >= config.CHECKPOINT_EVERY_N:
                save_checkpoint(prospects)
                save_cache()
                processed_since_checkpoint = 0

        while pending:
            # Attend au moins une fin de tâche, par petites fenêtres, afin de
            # pouvoir régulièrement vérifier les délais individuels dépassés.
            done, still_pending = futures_wait(pending, timeout=5, return_when=FIRST_COMPLETED)

            for future in done:
                _finalize(future, future_to_index[future], timed_out=False)

            now = time.monotonic()
            remaining = set()
            for future in still_pending:
                if now - start_times[future] > config.FUTURE_RESULT_TIMEOUT:
                    _finalize(future, future_to_index[future], timed_out=True)
                else:
                    remaining.add(future)
            pending = remaining

        progress.close()
    finally:
        # wait=False : les threads déjà "abandonnés" ci-dessus (timeout) sont
        # bornés en amont par MAX_TOTAL_REQUEST_SECONDS / MAX_DOMAIN_CRAWL_SECONDS
        # (utils/http.py et scrapers/website.py) : ils se terminent d'eux-mêmes
        # rapidement en arrière-plan, sans jamais bloquer la fin du programme.
        executor.shutdown(wait=False, cancel_futures=True)

    for p in prospects:
        if p.data_quality_score == 0 and p.prospecting_score == 0:
            score_prospect(p)

    save_checkpoint(prospects)
    save_cache()
    return prospects


# --------------------------------------------------------------------------
# STATISTIQUES TERMINAL
# --------------------------------------------------------------------------
def print_statistics(prospects: list[Prospect], duplicates_removed: int) -> None:
    def count_category(cat: str) -> int:
        return sum(1 for p in prospects if p.category == cat)

    def count_field(attr: str) -> int:
        return sum(1 for p in prospects if getattr(p, attr))

    print("=" * 60)
    print("MADAGASCAR PROSPECTOR")
    print("=" * 60)
    print(f"\nProspects trouvés : {len(prospects)}\n")
    print(f"Hôtels & hébergements : {count_category('hotel')}")
    print(f"Restaurants / cafés / bars : {count_category('restaurant')}")
    print(f"Tourisme (agences, tour-op, info) : {count_category('tourism_services')}\n")
    print(f"Téléphones : {count_field('phone')}")
    print(f"Emails : {count_field('email')}")
    print(f"Sites web : {count_field('website')}")
    print(f"Facebook : {count_field('facebook')}")
    print(f"Instagram : {count_field('instagram')}")
    print(f"WhatsApp : {count_field('whatsapp')}\n")
    print(f"Doublons supprimés : {duplicates_removed}")
    print("=" * 60)


# --------------------------------------------------------------------------
# MAIN
# --------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    categories = (
        {args.category: config.CATEGORIES[args.category]}
        if args.category else config.CATEGORIES
    )

    if args.city:
        if args.city not in config.CITIES:
            logger.error(
                "Ville inconnue: %s. Villes disponibles: %s",
                args.city, ", ".join(sorted(config.CITIES.keys())),
            )
            return 1
        cities = {args.city: config.CITIES[args.city]}
    else:
        cities = config.CITIES

    enable_websites = config.ENABLE_WEBSITE_CRAWLING and not args.no_websites
    max_results = config.MAX_TEST_RESULTS if args.test else None

    if args.test:
        logger.info("MODE TEST activé (max %d résultats)", config.MAX_TEST_RESULTS)

    already_done = load_checkpoint() if args.resume else {}

    logger.info("Début de la collecte Overpass (%d ville(s), %d catégorie(s))",
                len(cities), len(categories))
    raw_prospects = collect_raw_prospects(cities, categories, args.radius, max_results)
    logger.info("Collecte Overpass terminée : %d prospects bruts", len(raw_prospects))

    if not raw_prospects:
        logger.warning("Aucun prospect trouvé. Vérifiez la connectivité réseau vers Overpass.")
        print("Aucun résultat. Voir logs/scraper.log pour le détail.")
        return 0

    enriched = enrich_prospects(raw_prospects, already_done, enable_websites)

    deduped, duplicates_removed = deduplicate(enriched)
    for p in deduped:
        score_prospect(p)  # re-score final après fusion des doublons

    deduped.sort(key=lambda p: p.data_quality_score, reverse=True)

    if args.format in ("csv", "both") and config.EXPORT_CSV:
        export_csv(deduped)
    if args.format in ("excel", "both") and config.EXPORT_EXCEL:
        export_excel(deduped)

    print_statistics(deduped, duplicates_removed)
    print("\nExport terminé")
    print("=" * 15)
    if args.format in ("csv", "both"):
        print(f"\nCSV :\n{config.CSV_OUTPUT_FILE}")
    if args.format in ("excel", "both"):
        print(f"\nExcel :\n{config.EXCEL_OUTPUT_FILE}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
