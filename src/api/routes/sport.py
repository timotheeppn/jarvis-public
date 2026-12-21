"""Routes /api/v1 : sport, sommeil et poids.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import SeanceIn, _jour
from src.services import journal as journal_svc
from src.services import sport as sport_svc

router = APIRouter()


class SeanceAjout(SeanceIn):
    """Ajout rapide d'une séance ; `date` absente = aujourd'hui (fuseau configuré)."""

    date: str | None = Field(default=None, max_length=500)


@router.get("/sport")
def sport(date: str | None = Query(default=None)) -> dict:
    """Séances sur 7 et 30 jours (kiné à part), courbe poids/sommeil sur 14 jours."""
    return sport_svc.tableau(_jour(date))


@router.post("/sport/seances", status_code=201)
def ajouter_seance(saisie: SeanceAjout) -> dict:
    """Ajoute une séance au jour donné sans remplacer les autres. 422 si la catégorie est
    inconnue ou si la séance est vide.
    """
    jour = _jour(saisie.date)
    try:
        sport_svc.ajouter_seance(jour, saisie.model_dump(exclude={"date"}))
    except journal_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    return sport_svc.tableau(commun.today_local())


@router.delete("/sport/seances/{seance_id}")
def supprimer_seance(seance_id: int) -> dict:
    """Supprime une séance (définitivement : c'est une saisie, pas un historique). 404 sinon."""
    if not sport_svc.supprimer_seance(seance_id):
        raise HTTPException(404, "Séance introuvable")
    return sport_svc.tableau(commun.today_local())


class SommeilIn(BaseModel):
    """Durée d'une nuit passée, rangée sur le jour du réveil ; `null` l'efface."""

    sommeil_min: int | None = None


class PoidsIn(BaseModel):
    """Pesée d'un jour ; `null` l'efface."""

    poids_kg: float | None = None


@router.put("/sport/sommeil/{date}")
def saisir_sommeil(date: str, saisie: SommeilIn) -> dict:
    """Sommeil saisi après coup (ex. les nuits du week-end, le mardi). 422 si peu plausible."""
    jour = _jour(date)
    if jour > commun.today_local():
        raise HTTPException(422, "Impossible de noter le sommeil d'une nuit à venir.")
    try:
        journal_svc.saisir_sommeil(jour, saisie.sommeil_min)
    except journal_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    return sport_svc.tableau(commun.today_local())


@router.put("/sport/poids/{date}")
def saisir_poids(date: str, saisie: PoidsIn) -> dict:
    """Pesée d'un jour quelconque, passé compris (ex. historique 2025). 422 si peu plausible."""
    jour = _jour(date)
    if jour > commun.today_local():
        raise HTTPException(422, "Impossible de noter une pesée à venir.")
    try:
        journal_svc.saisir_poids(jour, saisie.poids_kg)
    except journal_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    return sport_svc.tableau(commun.today_local())
