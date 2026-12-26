"""Routes /api/v1 : méthode de la semaine, sessions Pilotest et bilan.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.database.connection import db_session
from src.services import bilan as bilan_svc
from src.services import semaine as semaine_svc
from src.services import tendances as tendances_svc

router = APIRouter()


class SemaineIn(BaseModel):
    mode: str | None = Field(default=None, max_length=500)
    priorites: list[str | None] | None = None
    faits: list[bool] | None = None


class PilotestIn(BaseModel):
    date: str = Field(max_length=500)
    duree_min: int | None = None
    score: float | None = None
    notes: str | None = Field(default=None, max_length=20_000)


def _semaine(action, *args):
    """Traduit les erreurs de saisie de la méthode en 422."""
    try:
        return action(*args)
    except semaine_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/semaine")
def semaine() -> dict:
    """Semaine en cours : mode, 3 priorités, compteurs face aux cibles, revue du dimanche."""
    return semaine_svc.etat(commun.today_local())


@router.put("/semaine/{lundi}")
def modifier_semaine(lundi: str, saisie: SemaineIn) -> dict:
    """Mode, priorités ou cases d'une semaine (désignée par son lundi). 422 si invalide."""
    _semaine(semaine_svc.modifier, lundi, saisie.mode, saisie.priorites, saisie.faits)
    return semaine_svc.etat(commun.today_local())


@router.post("/semaine/{lundi}/revue")
def terminer_revue(lundi: str) -> dict:
    """Revue du dimanche faite pour la semaine qui commence `lundi`."""
    _semaine(semaine_svc.terminer_revue, lundi, commun.now_local())
    return semaine_svc.etat(commun.today_local())


@router.get("/pilotest")
def pilotest() -> dict:
    """Sessions Pilotest (récentes d'abord) et série des scores."""
    return semaine_svc.pilotest()


@router.post("/pilotest", status_code=201)
def ajouter_pilotest(saisie: PilotestIn) -> dict:
    """Ajoute une session. 422 si la date, la durée ou le score (0-100) sont invalides."""
    _semaine(
        semaine_svc.ajouter_pilotest, saisie.date, saisie.duree_min, saisie.score, saisie.notes
    )
    return semaine_svc.pilotest()


@router.delete("/pilotest/{session_id}")
def supprimer_pilotest(session_id: int) -> dict:
    if not semaine_svc.supprimer_pilotest(session_id):
        raise HTTPException(404, "Session introuvable")
    return semaine_svc.pilotest()


@router.get("/bilan")
def bilan(periode: str = Query(default="semaine")) -> dict:
    """Bilan sur 7 (« semaine ») ou 30 (« mois ») jours glissants, comparé à la période
    précédente de même durée. 422 pour toute autre période.
    """
    try:
        return bilan_svc.bilan(periode, commun.today_local())
    except bilan_svc.BilanInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/tendances")
def tendances() -> dict:
    """Semaine en cours et 4 dernières face aux cibles, constats, habitudes et règles proposées."""
    with db_session() as conn:
        return tendances_svc.analyse(conn, commun.today_local())
