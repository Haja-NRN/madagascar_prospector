"""
utils/http.py
==============
Session HTTP partagée avec retries, timeout, User-Agent et rate limiting simple.
Utilisée à la fois par le module Overpass et par les scrapers de sites web.
"""

from __future__ import annotations
import time
import threading

import requests
from requests.adapters import HTTPAdapter
try:
    from urllib3.util.retry import Retry
except ImportError:  # pragma: no cover
    from requests.packages.urllib3.util.retry import Retry  # type: ignore

import config
from utils.logger import get_logger

logger = get_logger(__name__)

_last_request_lock = threading.Lock()
_last_request_time = 0.0


def build_session(max_retries: int = config.MAX_RETRIES) -> requests.Session:
    """Crée une session requests avec stratégie de retry raisonnable."""
    session = requests.Session()
    retry_strategy = Retry(
        total=max_retries,
        backoff_factor=1.0,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST", "HEAD"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": config.USER_AGENT})
    return session


def polite_delay(min_delay: float = config.REQUEST_DELAY) -> None:
    """
    Garantit un délai minimum entre deux requêtes sortantes (thread-safe),
    afin de ne jamais bombarder un serveur, même en cas d'exécution concurrente.
    """
    global _last_request_time
    with _last_request_lock:
        elapsed = time.monotonic() - _last_request_time
        wait = min_delay - elapsed
        if wait > 0:
            time.sleep(wait)
        _last_request_time = time.monotonic()


def safe_get(
    session: requests.Session,
    url: str,
    timeout: int = config.REQUEST_TIMEOUT,
    max_total_seconds: float | None = None,
    max_bytes: int = 3_000_000,
    **kwargs,
) -> requests.Response | None:
    """
    GET défensif : ne lève jamais d'exception, retourne None en cas d'échec.

    IMPORTANT : le paramètre `timeout` de requests ne borne PAS la durée totale
    d'une requête — il borne uniquement le temps entre deux paquets reçus.
    Un serveur qui envoie ses données très lentement (mais sans jamais dépasser
    ce délai entre deux octets) peut donc faire durer la requête indéfiniment.

    Pour éviter ce cas de blocage, cette fonction lit la réponse en flux
    (stream=True) et applique un plafond de temps TOTAL (`max_total_seconds`,
    par défaut `config.MAX_TOTAL_REQUEST_SECONDS`) ainsi qu'un plafond de taille
    (`max_bytes`), indépendamment du comportement du serveur.
    """
    max_total_seconds = max_total_seconds or config.MAX_TOTAL_REQUEST_SECONDS
    try:
        polite_delay()
        start = time.monotonic()
        response = session.get(url, timeout=timeout, stream=True, **kwargs)

        chunks: list[bytes] = []
        total_bytes = 0
        # IMPORTANT : chunk_size=1 est volontaire, pas une erreur de perf.
        # Avec un chunk_size plus grand (ex: 8192), iter_content() attend de
        # REMPLIR le buffer avant de rendre la main à la boucle Python — un
        # serveur qui envoie très peu de données (trickle) peut donc bloquer
        # indéfiniment malgré la vérification d'`elapsed` ci-dessous, puisque
        # cette vérification ne s'exécute qu'entre deux chunks. Lire octet
        # par octet garantit que le budget de temps est bien vérifié en
        # continu, quelle que soit la lenteur du serveur distant.
        for chunk in response.iter_content(chunk_size=1):
            if chunk:
                chunks.append(chunk)
                total_bytes += len(chunk)

            elapsed = time.monotonic() - start
            if elapsed > max_total_seconds:
                logger.warning(
                    "Temps total dépassé (%.1fs > %.1fs) sur %s, lecture interrompue",
                    elapsed, max_total_seconds, url,
                )
                break
            if total_bytes > max_bytes:
                logger.warning("Taille max dépassée sur %s, lecture interrompue", url)
                break

        # On "remplit" manuellement le contenu déjà lu pour que response.text
        # / response.content restent utilisables normalement en aval.
        response._content = b"".join(chunks)
        response._content_consumed = True
        response.close()
        return response
    except requests.exceptions.SSLError as exc:
        logger.warning("Erreur SSL sur %s: %s", url, exc)
    except requests.exceptions.Timeout:
        logger.warning("Timeout sur %s", url)
    except requests.exceptions.ConnectionError as exc:
        logger.warning("Erreur de connexion sur %s: %s", url, exc)
    except requests.exceptions.RequestException as exc:
        logger.warning("Erreur HTTP inattendue sur %s: %s", url, exc)
    except Exception as exc:  # dernier filet de sécurité, ne doit jamais stopper le scraping
        logger.error("Erreur non gérée sur %s: %s", url, exc)
    return None


def safe_head(
    session: requests.Session,
    url: str,
    timeout: int = config.REQUEST_TIMEOUT,
    **kwargs,
) -> requests.Response | None:
    """HEAD défensif, utilisé pour vérifier rapidement la disponibilité d'un site."""
    try:
        polite_delay()
        return session.head(url, timeout=timeout, allow_redirects=True, **kwargs)
    except requests.exceptions.RequestException as exc:
        logger.debug("HEAD échoué sur %s: %s", url, exc)
        return None
