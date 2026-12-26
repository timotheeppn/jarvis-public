"""Routes /api/v1 : données importées de l'app Santé (src/services/sante.py).

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter

from src.database.connection import db_session
from src.services import sante as sante_svc

router = APIRouter()


@router.get("/sante")
def lire() -> dict:
    """Dernière valeur, moyennes par mois et par an de chaque mesure importée. Lecture seule :
    l'import passe par `scripts/import_sante.py`."""
    with db_session() as conn:
        return sante_svc.tableau(conn)
