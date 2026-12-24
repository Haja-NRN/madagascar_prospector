"""
exporters/excel_exporter.py
=============================
Export des prospects au format Excel (.xlsx) avec mise en forme :
  - Feuille "Prospects" : données complètes, en-tête gras, filtres
    automatiques, première ligne figée, largeur de colonnes ajustée.
  - Feuille "Statistics" : indicateurs agrégés utiles pour la prospection.
"""

from __future__ import annotations
from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

import config
from models import Prospect
from utils.logger import get_logger

logger = get_logger(__name__)

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF")
MAX_COLUMN_WIDTH = 45
MIN_COLUMN_WIDTH = 10


def _build_statistics(prospects: list[Prospect]) -> pd.DataFrame:
    total = len(prospects)

    def count_category(cat: str) -> int:
        return sum(1 for p in prospects if p.category == cat)

    def count_field(attr: str) -> int:
        return sum(1 for p in prospects if getattr(p, attr))

    stats = [
        ("Nombre total de prospects", total),
        ("Hôtels & hébergements", count_category("hotel")),
        ("Restaurants / cafés / bars", count_category("restaurant")),
        ("Agences de voyage / tour-opérateurs / info touristique", count_category("tourism_services")),
        ("Avec téléphone", count_field("phone")),
        ("Avec email", count_field("email")),
        ("Avec site web", count_field("website")),
        ("Avec Facebook", count_field("facebook")),
        ("Avec Instagram", count_field("instagram")),
        ("Avec WhatsApp", count_field("whatsapp")),
        ("Score qualité moyen", round(sum(p.data_quality_score for p in prospects) / total, 1) if total else 0),
        ("Score prospection moyen", round(sum(p.prospecting_score for p in prospects) / total, 1) if total else 0),
    ]
    return pd.DataFrame(stats, columns=["Indicateur", "Valeur"])


def export_excel(prospects: list[Prospect], output_path: Path = config.EXCEL_OUTPUT_FILE) -> Path:
    """Exporte la liste de prospects en Excel avec mise en forme et feuille de stats."""
    columns = Prospect.export_columns()
    rows = [p.to_dict() for p in prospects]
    df = pd.DataFrame(rows, columns=columns)
    stats_df = _build_statistics(prospects)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Prospects", index=False)
        stats_df.to_excel(writer, sheet_name="Statistics", index=False)

        _format_sheet(writer.sheets["Prospects"], df)
        _format_sheet(writer.sheets["Statistics"], stats_df)

    logger.info("Export Excel terminé : %s (%d lignes)", output_path, len(df))
    return output_path


def _format_sheet(worksheet, df: pd.DataFrame) -> None:
    n_rows, n_cols = df.shape

    # En-tête stylé
    for col_idx in range(1, n_cols + 1):
        cell = worksheet.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center", wrap_text=False)

    # Filtres automatiques sur toute la plage
    last_col_letter = get_column_letter(n_cols)
    worksheet.auto_filter.ref = f"A1:{last_col_letter}{n_rows + 1}"

    # Première ligne figée
    worksheet.freeze_panes = "A2"

    # Largeur de colonnes ajustée au contenu (bornée pour rester lisible)
    for col_idx, column_name in enumerate(df.columns, start=1):
        max_len = len(str(column_name))
        sample = df.iloc[:, col_idx - 1].head(200)
        for value in sample:
            text = "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value)
            if len(text) > max_len:
                max_len = len(text)
        width = min(max(max_len + 2, MIN_COLUMN_WIDTH), MAX_COLUMN_WIDTH)
        worksheet.column_dimensions[get_column_letter(col_idx)].width = width
