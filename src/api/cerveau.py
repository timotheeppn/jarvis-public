"""API du second cerveau (/api/v1/cerveau) : note du jour, propositions, annulation.

Même jeton et mêmes conventions que `src/api/jarvis.py` (422 en français, 404, 409). Après une
écriture, on renvoie l'état complet du jour concerné, plus l'id de l'action pour pouvoir l'annuler.
"""

from __future__ import annotations

import datetime as dt
import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes.commun import _jour
from src.cerveau import analyse, ia, resume, service
from src.core.tz import now_local
from src.database.connection import db_session
from src.services import journee

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/cerveau", tags=["cerveau"])


class NoteIn(BaseModel):
    """Texte ajouté à la note du jour ; `date` absente = aujourd'hui (fuseau configuré)."""

    texte: str = Field(max_length=service.TEXTE_MAX)
    source: Literal["pc", "telephone", "tablette"] = "pc"
    date: str | None = Field(default=None, max_length=500)
    # Note écrite hors ligne sur le téléphone, envoyée plus tard : heure locale où elle a été
    # écrite (AAAA-MM-JJTHH:MM), pour la règle de la nuit.
    ecrit_le: dt.datetime | None = None


class ValidationIn(BaseModel):
    """Corrections facultatives avant de valider : seuls les champs envoyés comptent."""

    type: str | None = Field(default=None, max_length=500)
    titre: str | None = Field(default=None, max_length=500)
    axe: str | None = Field(default=None, max_length=500)
    projet: str | None = Field(default=None, max_length=500)
    echeance: str | None = Field(default=None, max_length=500)
    duree_min: int | None = Field(default=None, ge=1, le=1440)
    priorite: int | None = None
    genre: Literal["devoir", "examen"] | None = None
    objectif_id: int | None = None
    heure: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    heure_fin: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    categorie: str | None = Field(default=None, max_length=500)  # séance
    exercices: str | None = Field(default=None, max_length=1000)  # séance
    valeur: str | None = Field(default=None, max_length=20)  # mesure (« 72,4 », « 7h30 »)


def _executer(action, *args):
    """Exécute une écriture du service dans une transaction et traduit ses erreurs en HTTP."""
    try:
        with db_session() as conn:
            return action(conn, *args)
    except service.NoteInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    except service.ActionImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


def _etat_de_proposition(proposition_id: int, action_id: int | None) -> dict:
    with db_session() as conn:
        p = service.proposition(conn, proposition_id)
        return {**service.etat_jour(conn, p["date_note"]), "action_id": action_id}


@router.post("/notes", status_code=201)
def ajouter_note(saisie: NoteIn) -> dict:
    """Ajoute un morceau à la note du jour, réanalyse la note, fait trier le texte libre par
    Claude et renvoie l'état du jour, avec `tri` : off, rien, fait ou echec."""
    jour = _jour(saisie.date).isoformat()
    ecrit = saisie.ecrit_le.replace(tzinfo=None) if saisie.ecrit_le else None
    if ecrit and ecrit > now_local().replace(tzinfo=None):
        ecrit = None  # horloge du téléphone en avance : heure d'arrivée
    _executer(service.ajouter, jour, saisie.texte, saisie.source, ecrit)
    tri = service.trier(jour)
    with db_session() as conn:
        return {**service.etat_jour(conn, jour), "tri": tri}


@router.post("/notes/{date}/trier")
def trier_note(date: str) -> dict:
    """Redemande à Claude de trier le texte libre du jour (bouton « Demander à Claude »)."""
    jour = _jour(None if date == "aujourdhui" else date).isoformat()
    tri = service.trier(jour, forcer=True)
    with db_session() as conn:
        return {**service.etat_jour(conn, jour), "tri": tri}


@router.get("/notes/{date}")
def lire_note(date: str) -> dict:
    """Note d'un jour (morceaux, blocs, propositions de ce jour) ; `aujourdhui` = le jour courant.
    422 si la date est illisible."""
    jour = _jour(None if date == "aujourdhui" else date).isoformat()
    with db_session() as conn:
        return service.etat_jour(conn, jour)


@router.get("/date")
def reperer_date(texte: str = Query(max_length=500), ref: str | None = None) -> dict:
    """Date reconnue dans un texte en cours de saisie (champ d'ajout rapide des tâches) :
    {date, debut, fin} (positions en caractères, mot de liaison compris), date nulle sinon."""
    trouvee = analyse.trouver_date(texte, _jour(ref))
    if trouvee is None:
        return {"date": None, "debut": None, "fin": None}
    debut, fin, date = trouvee
    return {"date": date.isoformat(), "debut": debut, "fin": fin}


@router.get("/propositions")
def lister_propositions(statut: str | None = Query(None)) -> list[dict]:
    """Propositions, toutes ou d'un statut (proposee, validee, refusee), les plus récentes d'abord."""
    return _executer(service.propositions, statut)


@router.post("/propositions/{proposition_id}/valider")
def valider(proposition_id: int, saisie: ValidationIn | None = None) -> dict:
    """Valide une proposition (une tâche est écrite dans sa table de destination).
    409 si elle est déjà traitée ou encore de type inconnu."""
    modifs = saisie.model_dump(exclude_unset=True) if saisie else {}
    action_id = _executer(service.valider, proposition_id, modifs)
    with db_session() as conn:
        p = service.proposition(conn, proposition_id)
    if p and p["type"] == "rdv" and p.get("echeance"):
        # R-CONFLIT : le rendez-vous chevauche une session prévue → le plan de ce jour est refait
        try:
            journee.replanifier_si_conflit(dt.date.fromisoformat(p["echeance"]), now_local())
        except Exception:  # agenda en panne… : la validation reste faite, la boucle réessaiera
            log.exception("Plan non refait après le rendez-vous %s", proposition_id)
    return _etat_de_proposition(proposition_id, action_id)


@router.post("/propositions/{proposition_id}/refuser")
def refuser(proposition_id: int) -> dict:
    action_id = _executer(service.refuser, proposition_id)
    return _etat_de_proposition(proposition_id, action_id)


@router.post("/actions/{action_id}/annuler")
def annuler(action_id: int) -> dict:
    """Annule une validation (la ligne écrite est supprimée) ou un refus."""
    proposition_id = _executer(service.annuler, action_id)
    return _etat_de_proposition(proposition_id, None)


# ─── Résumé de la semaine ────────────────────────────────────────────


def _etat_resume(lundi) -> dict:
    with db_session() as conn:
        lu = resume.lire(conn, lundi)
        liste = resume.semaines(conn)
    return {
        "lundi": lundi.isoformat(),
        "dimanche": (lundi + dt.timedelta(days=6)).isoformat(),
        "etiquette": resume.etiquette(lundi),
        "resume": lu,
        "semaines": liste,
        "ia": ia.programme() is not None,
    }


@router.get("/resume")
def lire_resume(semaine: str | None = None) -> dict:
    """Résumé de la semaine qui contient le jour `semaine` (cette semaine par défaut), s'il existe,
    et la liste des semaines résumées."""
    return _etat_resume(resume.lundi_de(_jour(semaine)))


@router.post("/resume")
def ecrire_resume(semaine: str | None = None) -> dict:
    """Fait (ré)écrire le résumé par Claude (de 20 s à 1 min). 422 si la semaine est vide, 503 si
    Claude ne répond pas."""
    lundi = resume.lundi_de(_jour(semaine))
    try:
        resume.ecrire(lundi)
    except resume.RienAResumer as exc:
        raise HTTPException(422, str(exc)) from exc
    except ia.IAIndisponible as exc:
        raise HTTPException(503, f"Claude n'a pas pu écrire le résumé : {exc}") from exc
    return _etat_resume(lundi)
