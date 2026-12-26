"""Route /api/v1 : météo des villes réglées.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter

from src.api.routes import commun
from src.services import meteo as meteo_svc

router = APIRouter()


@router.get("/meteo")
def meteo() -> dict:
    """Prévisions sur 7 jours par ville ; liste vide sans réglage ou service injoignable."""
    return {"villes": meteo_svc.previsions(commun.today_local())}
