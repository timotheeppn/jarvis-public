"""Routes /api/v1 : pilote : programmes, étapes et liens.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import StatutProjet, TacheMaj
from src.services import pilote as pilote_svc

router = APIRouter()


class ProgrammeIn(BaseModel):
    nom: str = Field(min_length=1, max_length=200)
    organisme: str | None = Field(default=None, max_length=200)
    pays: str | None = Field(default=None, max_length=100)
    url: str | None = Field(default=None, max_length=2000)
    statut: str | None = Field(default=None, max_length=500)
    ouverture: str | None = Field(default=None, max_length=500)
    date_limite: str | None = Field(default=None, max_length=500)
    financement: str | None = Field(default=None, max_length=500)
    langue: str | None = Field(default=None, max_length=100)
    conditions: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)


class EtapeIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    programme_id: int | None = None
    echeance: str | None = Field(default=None, max_length=500)


class LienPiloteIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    url: str | None = Field(default=None, max_length=2000)
    categorie: str = Field(default="Autre", max_length=500)
    notes: str | None = Field(default=None, max_length=2000)


def _pilote(action, *args):
    """Traduit les erreurs de saisie du projet pilote en 422."""
    try:
        return action(*args)
    except pilote_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/pilote")
def pilote() -> dict:
    """Programmes (avec étapes, jours restants, badge « date limite proche »), parcours, liens."""
    return pilote_svc.tableau(commun.today_local())


@router.post("/pilote/programmes", status_code=201)
def creer_programme(saisie: ProgrammeIn) -> dict:
    """Ajoute un programme cadets. La date limite ne peut pas précéder l'ouverture (422)."""
    _pilote(pilote_svc.creer_programme, saisie.model_dump(exclude_none=True))
    return pilote_svc.tableau(commun.today_local())


@router.patch("/pilote/programmes/{programme_id}")
def statut_programme(programme_id: int, saisie: StatutProjet) -> dict:
    """Change seulement le statut d'un programme (les autres champs sont gardés)."""
    if not _pilote(pilote_svc.changer_statut, programme_id, saisie.statut):
        raise HTTPException(404, "Programme introuvable")
    return pilote_svc.tableau(commun.today_local())


@router.post("/pilote/etapes", status_code=201)
def ajouter_etape_pilote(saisie: EtapeIn) -> dict:
    """Ajoute une étape à un programme, ou au parcours général si `programme_id` est absent."""
    if saisie.programme_id is not None and not pilote_svc.programme_existe(saisie.programme_id):
        raise HTTPException(404, "Programme introuvable")
    _pilote(pilote_svc.ajouter_etape, saisie.programme_id, saisie.titre, saisie.echeance)
    return pilote_svc.tableau(commun.today_local())


@router.patch("/pilote/etapes/{etape_id}")
def cocher_etape_pilote(etape_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche une étape. 404 si elle n'existe pas."""
    if not pilote_svc.etape_existe(etape_id):
        raise HTTPException(404, "Étape introuvable")
    pilote_svc.cocher_etape(etape_id, saisie.fait)
    return pilote_svc.tableau(commun.today_local())


@router.delete("/pilote/etapes/{etape_id}")
def supprimer_etape_pilote(etape_id: int) -> dict:
    """Supprime une étape. 404 si elle n'existe pas."""
    if not pilote_svc.etape_existe(etape_id):
        raise HTTPException(404, "Étape introuvable")
    pilote_svc.supprimer_etape(etape_id)
    return pilote_svc.tableau(commun.today_local())


@router.post("/pilote/liens", status_code=201)
def ajouter_lien_pilote(saisie: LienPiloteIn) -> dict:
    """Ajoute un lien utile (catégorie dans une liste fermée, sinon 422)."""
    _pilote(pilote_svc.ajouter_lien, saisie.titre, saisie.url, saisie.categorie, saisie.notes)
    return pilote_svc.tableau(commun.today_local())


@router.delete("/pilote/liens/{lien_id}")
def supprimer_lien_pilote(lien_id: int) -> dict:
    """Supprime un lien utile. 404 si l'id n'existe pas."""
    if not pilote_svc.lien_existe(lien_id):
        raise HTTPException(404, "Lien introuvable")
    pilote_svc.supprimer_lien(lien_id)
    return pilote_svc.tableau(commun.today_local())
