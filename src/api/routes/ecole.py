"""Routes /api/v1 : école : cours et travaux.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.services import ecole as ecole_svc

router = APIRouter()


class CoursIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    intitule: str = Field(min_length=1, max_length=200)
    semestre: str = Field(min_length=1, max_length=40)


class CoursMaj(BaseModel):
    en_cours: bool | None = None
    note: str | None = Field(default=None, max_length=20)


class TravailIn(BaseModel):
    genre: str = Field(max_length=500)
    titre: str = Field(min_length=1, max_length=200)
    date_echeance: str = Field(max_length=500)
    cours_id: int | None = None


class TravailMaj(BaseModel):
    fait: bool | None = None
    note_obtenue: str | None = Field(default=None, max_length=20)


class RevisionIn(BaseModel):
    uv: str = Field(min_length=1, max_length=20)
    date: str = Field(max_length=10)
    minutes: int = Field(ge=0, le=720)


def _ecole(action, *args):
    """Traduit les erreurs de saisie de l'école en 422."""
    try:
        return action(*args)
    except ecole_svc.EcoleInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/ecole")
def ecole() -> dict:
    """Cours, devoirs, examens (avec jours restants) et notions apprises du journal."""
    return ecole_svc.tableau(commun.today_local())


@router.post("/ecole/cours", status_code=201)
def ajouter_cours(saisie: CoursIn) -> dict:
    """Ajoute un cours au semestre. 422 si le couple (semestre, code) existe déjà."""
    _ecole(ecole_svc.ajouter_cours, saisie.code, saisie.intitule, saisie.semestre)
    return ecole_svc.tableau(commun.today_local())


@router.patch("/ecole/cours/{cours_id}")
def modifier_cours(cours_id: int, saisie: CoursMaj) -> dict:
    """Marque un cours « en cours » ou non, et/ou enregistre sa note."""
    if not ecole_svc.modifier_cours(cours_id, saisie.en_cours, saisie.note):
        raise HTTPException(404, "Cours introuvable")
    return ecole_svc.tableau(commun.today_local())


@router.post("/ecole/travaux", status_code=201)
def ajouter_travail(saisie: TravailIn) -> dict:
    """Ajoute un devoir ou un examen. C'est une tâche avec échéance : le compagnon le
    rappelle donc dans les « tâches du jour » sans code supplémentaire.
    """
    _ecole(
        ecole_svc.ajouter_travail, saisie.genre, saisie.titre, saisie.date_echeance, saisie.cours_id
    )
    return ecole_svc.tableau(commun.today_local())


@router.patch("/ecole/travaux/{travail_id}")
def maj_travail(travail_id: int, saisie: TravailMaj) -> dict:
    """Coche un devoir / un examen passé et/ou enregistre la note. 404 pour une tâche ordinaire."""
    if not _ecole(ecole_svc.maj_travail, travail_id, saisie.fait, saisie.note_obtenue):
        raise HTTPException(404, "Devoir ou examen introuvable")
    return ecole_svc.tableau(commun.today_local())


@router.delete("/ecole/travaux/{travail_id}")
def supprimer_travail(travail_id: int) -> dict:
    """Annule un devoir ou un examen (il reste en base mais n'est plus listé)."""
    if not ecole_svc.supprimer_travail(travail_id):
        raise HTTPException(404, "Devoir ou examen introuvable")
    return ecole_svc.tableau(commun.today_local())


@router.post("/ecole/revisions")
def noter_revision(saisie: RevisionIn) -> dict:
    """Temps révisé un jour pour une UV du plan (total du jour, 0 l'efface). 422 si l'UV n'est pas
    dans un plan ou si la date est hors du plan."""
    aujourdhui = commun.today_local()
    _ecole(ecole_svc.noter_revision, saisie.uv, saisie.date, saisie.minutes, aujourdhui)
    return ecole_svc.tableau(aujourdhui)
