"""Journal des logs de Jarvis : un fichier texte tournant, lisible depuis la page /logs.

Fichier : `~/.local/state/jarvis/jarvis.log` (1 Mo × 5 fichiers), ou `JARVIS_LOG_FILE`.
Une ligne = `AAAA-MM-JJ HH:MM:SS NIVEAU source : message` ; une trace d'erreur suit sur les
lignes suivantes. L'interface Next.js écrit dans le même fichier, au même format.

Règle : on note les erreurs, les lenteurs et les démarrages, jamais les données saisies
(pas le texte des notes, pas les montants).
"""

from __future__ import annotations

import logging
import os
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

TAILLE_MAX = 1_000_000  # octets par fichier
NB_FICHIERS = 5  # fichier courant + 4 anciens (rotation)
FORMAT = "%(asctime)s %(levelname)s %(name)s : %(message)s"
FORMAT_DATE = "%Y-%m-%d %H:%M:%S"
NIVEAUX = ("ERROR", "WARNING", "INFO")
_LIGNE = re.compile(
    r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) (ERROR|WARNING|INFO|DEBUG|CRITICAL) (\S+) : (.*)$"
)

journal = logging.getLogger("jarvis")
# Les services écrivent sous leur nom de module (`src.services.agenda`…) : même fichier.
_LOGGERS = (journal, logging.getLogger("src"))


def chemin() -> Path:
    defaut = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "jarvis"
    return Path(os.environ.get("JARVIS_LOG_FILE") or defaut / "jarvis.log")


def configurer() -> None:
    """Branche le fichier tournant sur les loggers « jarvis » et « src » (une fois par chemin)."""
    fichier = chemin()
    if any(
        isinstance(h, RotatingFileHandler) and Path(h.baseFilename) == fichier.resolve()
        for h in journal.handlers
    ):
        return
    for logger in _LOGGERS:  # autre chemin (tests) : on remplace
        for h in list(logger.handlers):
            logger.removeHandler(h)
            h.close()
    fichier.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        fichier, maxBytes=TAILLE_MAX, backupCount=NB_FICHIERS - 1, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter(FORMAT, FORMAT_DATE))
    for logger in _LOGGERS:
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False


def lire(n: int = 200, niveau: str | None = None) -> list[dict]:
    """Les `n` dernières entrées (les plus récentes en dernier), filtrées par niveau.

    Une entrée regroupe sa ligne et les lignes de trace qui la suivent.
    """
    fichier = chemin()
    if not fichier.exists():
        return []
    # Le fichier courant suffit presque toujours ; on complète avec le précédent si besoin.
    lignes: list[str] = []
    for f in (fichier.with_name(fichier.name + ".1"), fichier):
        if f.exists():
            lignes += f.read_text(encoding="utf-8", errors="replace").splitlines()
    entrees: list[dict] = []
    for ligne in lignes:
        m = _LIGNE.match(ligne)
        if m:
            entrees.append(
                {"date": m[1], "niveau": m[2], "source": m[3], "message": m[4], "trace": ""}
            )
        elif entrees and ligne.strip():
            entrees[-1]["trace"] += ("\n" if entrees[-1]["trace"] else "") + ligne
    if niveau:
        entrees = [e for e in entrees if e["niveau"] == niveau]
    return entrees[-n:]
