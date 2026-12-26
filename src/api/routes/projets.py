"""Routes /api/v1 : projet perso (NLH) : phases, tâches, liens, notes, to-do.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import StatutProjet, TacheMaj, _jour
from src.services import projets as projets_svc

router = APIRouter()


class NlhJour(BaseModel):
    """Avancée NLH du jour : texte libre et pourcentage global 0–100, écrits dans le journal."""

    nlh_avancement: str | None = Field(default=None, max_length=2000)
    nlh_pct: int | None = Field(default=None, ge=0, le=100)


class ProjetIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    objectif_id: int | None = None


class Libelle(BaseModel):
    titre: str = Field(min_length=1, max_length=200)


class LienIn(BaseModel):
    """Lien rapide d'un projet. L'URL doit commencer par https:// (vérifié par le service :
    pas de javascript:, pas de http en clair, pas d'espace).
    """

    titre: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=1, max_length=2000)


class LienMaj(BaseModel):
    titre: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=2000)


class NoteIn(BaseModel):
    texte: str = Field(min_length=1, max_length=4000)
    date: str | None = Field(default=None, max_length=500)


def _projet(action, *args):
    """Traduit les erreurs de saisie des projets en 422."""
    try:
        return action(*args)
    except projets_svc.ProjetInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/projets")
def projets() -> dict:
    """NLH (journal, liens, notes, to-do) puis les autres projets en cours ou en pause."""
    return projets_svc.tableau(commun.today_local())


@router.put("/projets/nlh/jour")
def noter_nlh(saisie: NlhJour) -> dict:
    """Avancée du jour et pourcentage NLH, écrits dans le journal (fusion). Un texte vide
    est enregistré comme absent, pas comme chaîne vide.
    """
    texte = (saisie.nlh_avancement or "").strip() or None
    _projet(projets_svc.noter_nlh, commun.today_local(), texte, saisie.nlh_pct)
    return projets_svc.tableau(commun.today_local())


@router.post("/projets", status_code=201)
def creer_projet(saisie: ProjetIn) -> dict:
    """Crée un projet, éventuellement lié à un objectif existant (422 sinon)."""
    _projet(projets_svc.creer_projet_jarvis, saisie.titre, saisie.description, saisie.objectif_id)
    return projets_svc.tableau(commun.today_local())


@router.patch("/projets/{projet_id}")
def statut_projet(projet_id: int, saisie: StatutProjet) -> dict:
    """Change le statut d'un projet. Terminé ou abandonné : il disparaît de la page."""
    _projet(projets_svc._cle, str(projet_id))
    try:
        projets_svc.changer_statut(projet_id, saisie.statut)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return projets_svc.tableau(commun.today_local())


@router.post("/projets/{projet_id}/phases", status_code=201)
def ajouter_phase(projet_id: int, saisie: Libelle) -> dict:
    """Ajoute une phase en dernière position. 422 si le projet n'existe pas."""
    _projet(projets_svc.ajouter_phase_jarvis, projet_id, saisie.titre)
    return projets_svc.tableau(commun.today_local())


@router.post("/projet-phases/{phase_id}/taches", status_code=201)
def ajouter_tache_projet(phase_id: int, saisie: Libelle) -> dict:
    """Ajoute une tâche à une phase. 422 si la phase n'existe pas."""
    _projet(projets_svc.ajouter_tache_jarvis, phase_id, saisie.titre)
    return projets_svc.tableau(commun.today_local())


@router.patch("/projet-taches/{tache_id}")
def cocher_tache_projet(tache_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche une tâche de projet. 404 si elle n'existe pas."""
    if not projets_svc.cocher_tache_jarvis(tache_id, bool(saisie.fait)):
        raise HTTPException(404, "Tâche introuvable")
    return projets_svc.tableau(commun.today_local())


@router.post("/projets/{projet}/liens", status_code=201)
def ajouter_lien_projet(projet: str, saisie: LienIn) -> dict:
    """Ajoute un lien rapide (`projet` = « nlh » ou id). URL https:// obligatoire."""
    _projet(projets_svc.ajouter_lien_jarvis, projet, saisie.titre, saisie.url)
    return projets_svc.tableau(commun.today_local())


@router.patch("/projet-liens/{lien_id}")
def modifier_lien_projet(lien_id: int, saisie: LienMaj) -> dict:
    """Renomme un lien ou corrige son adresse ; les champs absents sont gardés."""
    if not _projet(projets_svc.modifier_lien_jarvis, lien_id, saisie.titre, saisie.url):
        raise HTTPException(404, "Lien introuvable")
    return projets_svc.tableau(commun.today_local())


@router.delete("/projet-liens/{lien_id}")
def supprimer_lien_projet(lien_id: int) -> dict:
    """Supprime un lien rapide. 404 si l'id n'existe pas."""
    if not projets_svc.supprimer_lien_jarvis(lien_id):
        raise HTTPException(404, "Lien introuvable")
    return projets_svc.tableau(commun.today_local())


@router.post("/projets/{projet}/notes", status_code=201)
def ajouter_note_projet(projet: str, saisie: NoteIn) -> dict:
    """Ajoute une note datée (aujourd'hui par défaut) à NLH ou à un projet."""
    jour = _jour(saisie.date)
    _projet(projets_svc.ajouter_note_jarvis, projet, jour.isoformat(), saisie.texte)
    return projets_svc.tableau(commun.today_local())


@router.delete("/projet-notes/{note_id}")
def supprimer_note_projet(note_id: int) -> dict:
    """Supprime une note datée. 404 si l'id n'existe pas."""
    if not projets_svc.supprimer_note_jarvis(note_id):
        raise HTTPException(404, "Note introuvable")
    return projets_svc.tableau(commun.today_local())


@router.patch("/projet-todo/{todo_id}")
def cocher_todo(todo_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche un point de la to-do NLH (ou d'un projet). 404 s'il n'existe pas."""
    if not projets_svc.cocher_todo_jarvis(todo_id, bool(saisie.fait)):
        raise HTTPException(404, "Tâche introuvable")
    return projets_svc.tableau(commun.today_local())
