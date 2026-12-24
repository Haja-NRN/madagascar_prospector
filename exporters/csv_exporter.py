"""
exporters/csv_exporter.py
===========================
Export des prospects au format CSV (UTF-8 avec BOM pour compatibilité Excel,
accents français/malgaches préservés).
"""

from __future__ import annotations
from pathlib import Path

import pandas as pd

import config
from models import Prospect
from utils.logger import get_logger

logger = get_logger(__name__)


def export_csv(prospects: list[Prospect], output_path: Path = config.CSV_OUTPUT_FILE) -> Path:
    """Exporte la liste de prospects en CSV. Retourne le chemin du fichier créé."""
    columns = Prospect.export_columns()
    rows = [p.to_dict() for p in prospects]
    df = pd.DataFrame(rows, columns=columns)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig ajoute un BOM : Excel Windows détecte alors correctement l'UTF-8
    df.to_csv(output_path, index=False, encoding="utf-8-sig")

    logger.info("Export CSV terminé : %s (%d lignes)", output_path, len(df))
    return output_path
