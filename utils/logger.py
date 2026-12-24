"""
utils/logger.py
================
Configuration centralisée du logging (console + fichier logs/scraper.log).
"""

from __future__ import annotations
import logging
import sys

import config


def get_logger(name: str = "madagascar_prospector") -> logging.Logger:
    """Retourne un logger configuré (idempotent : ne duplique pas les handlers)."""
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Handler fichier : tout est loggé (DEBUG+)
    file_handler = logging.FileHandler(config.LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    # Handler console : uniquement INFO+ pour ne pas noyer l'utilisateur
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False

    return logger
