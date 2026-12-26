"""Routes /api/v1 : concentration et minuteur Pomodoro.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import _jour
from src.services import accueil as accueil_svc
from src.services import concentration as concentration_svc
from src.services import journal as journal_svc
from src.services import minuteur as minuteur_svc
from src.services import objectifs as objectifs_svc

router = APIRouter()


class DemarrageIn(BaseModel):
    """Démarrage du chrono : domaine et objectif liés sont facultatifs."""

    domaine: str | None = Field(default=None, max_length=500)
    objectif_id: int | None = None


class MinuteurIn(BaseModel):
    """Réglages d'une séance Pomodoro. Les bornes 1–180 min sont vérifiées explicitement
    (message clair) plutôt que par `Field`, dont l'erreur serait une liste technique.
    """

    travail_min: int = 25
    pause_min: int = 5
    pause_longue: bool = False
    domaine: str | None = Field(default=None, max_length=500)
    objectif_id: int | None = None


class AjoutConcentration(BaseModel):
    """Temps de concentration fait sans le chrono ; bornes vérifiées par le service."""

    minutes: int
    domaine: str | None = Field(default=None, max_length=500)
    date: str | None = Field(default=None, max_length=500)  # AAAA-MM-JJ ; aujourd'hui par défaut
    # Heure de début réelle (séance hors ligne) : fixe le jour, et un renvoi
    # de la même séance est ignoré.
    debut: dt.datetime | None = None


def _etat_concentration(jour: dt.date) -> dict:
    """Session active ou en pause (temps écoulé calculé côté serveur), sessions et total du jour."""
    sessions = concentration_svc.du_jour(jour)
    return {
        "date": jour.isoformat(),
        "active": concentration_svc.active(commun.now_local()),
        "en_pause": concentration_svc.en_pause(commun.now_local()),
        "sessions": sessions,
        "total_min": round(sum(s["duree_min"] or 0 for s in sessions), 1),
    }


@router.get("/concentration")
def concentration(date: str | None = Query(default=None)) -> dict:
    """État du chrono pour un jour : la source de vérité est le serveur, ce qui permet au
    chrono de survivre à un rechargement de page.
    """
    return _etat_concentration(_jour(date))


@router.post("/concentration/demarrer", status_code=201)
def demarrer_concentration(saisie: DemarrageIn) -> dict:
    """Démarre une session. 409 si une session (chrono ou minuteur) tourne déjà, 422 si le
    domaine est inconnu.
    """
    if saisie.domaine is not None and saisie.domaine not in objectifs_svc.DOMAINES:
        raise HTTPException(422, f"Domaine inconnu : {saisie.domaine!r}.")
    try:
        concentration_svc.demarrer(commun.now_local(), saisie.domaine, saisie.objectif_id)
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    return _etat_concentration(commun.today_local())


@router.post("/concentration/arreter")
def arreter_concentration() -> dict:
    """Arrête la session en cours : durée à la seconde, ajoutée au `focus_min` du journal du
    jour de la session (fusion, plafonnée à 24 h). 409 s'il n'y a rien à arrêter.
    """
    try:
        session = concentration_svc.arreter(commun.now_local())
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    etat = _etat_concentration(dt.date.fromisoformat(session["date"]))
    return {
        **etat,
        "arretee": session,
        "journal_focus_min": (journal_svc.lire(session["date"]) or {}).get("focus_min"),
    }


@router.post("/concentration/pause")
def pause_concentration() -> dict:
    """Met le chrono en pause : la session est enregistrée et le compteur gardé en base, donc
    commun à tous les appareils. 409 s'il ne tourne pas (rien en cours, ou minuteur).
    """
    maintenant = commun.now_local()
    try:
        if minuteur_svc.etat(maintenant)["phase"] == "travail":
            raise concentration_svc.ConcentrationImpossible("Le minuteur tourne, pas le chrono.")
        concentration_svc.arreter(maintenant, pause=True)
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    return _etat_concentration(commun.today_local())


@router.post("/concentration/reprendre")
def reprendre_concentration() -> dict:
    """Reprend le chrono en pause, compteur là où il était. 409 s'il n'est pas en pause."""
    try:
        concentration_svc.reprendre(commun.now_local())
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    return _etat_concentration(commun.today_local())


def _minuteur(action, *args) -> dict:
    """Exécute une action du minuteur à l'heure du serveur ; renvoie minuteur + chrono.
    409 si l'action n'a pas de sens dans l'état courant (ex. reprendre sans pause).
    """
    try:
        etat = action(commun.now_local(), *args)
    except minuteur_svc.MinuteurImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"minuteur": etat, "concentration": _etat_concentration(commun.today_local())}


@router.get("/minuteur")
def minuteur() -> dict:
    """État du minuteur. La lecture fait aussi avancer les phases échues (travail → pause →
    prêt) : un onglet qui dormait retrouve un état juste, séances closes à l'heure exacte.
    """
    return _minuteur(minuteur_svc.etat)


@router.post("/minuteur/demarrer")
def demarrer_minuteur(saisie: MinuteurIn) -> dict:
    """Lance une séance de travail Pomodoro. 422 si les durées sortent de 1–180 min ou si le
    domaine est inconnu, 409 si le minuteur ou le chrono tourne déjà.
    """
    if saisie.domaine is not None and saisie.domaine not in objectifs_svc.DOMAINES:
        raise HTTPException(422, f"Domaine inconnu : {saisie.domaine!r}.")
    for nom, valeur in (("Travail", saisie.travail_min), ("Pause", saisie.pause_min)):
        if not minuteur_svc.BORNES_MIN[0] <= valeur <= minuteur_svc.BORNES_MIN[1]:
            raise HTTPException(422, f"{nom} : entre 1 et 180 minutes.")
    return _minuteur(
        minuteur_svc.demarrer,
        saisie.travail_min,
        saisie.pause_min,
        saisie.pause_longue,
        saisie.domaine,
        saisie.objectif_id,
    )


@router.post("/minuteur/{action}")
def action_minuteur(action: str) -> dict:
    """Pause, reprendre, passer la pause ou arrêter. Liste fermée : 404 pour toute autre action."""
    actions = {
        "pause": minuteur_svc.suspendre,
        "reprendre": minuteur_svc.reprendre,
        "passer": minuteur_svc.passer_pause,
        "arreter": minuteur_svc.arreter,
    }
    if action not in actions:
        raise HTTPException(404, "Action inconnue")
    return _minuteur(actions[action])


@router.post("/concentration/ajouter", status_code=201)
def ajouter_concentration(saisie: AjoutConcentration) -> dict:
    """Ajoute du temps de concentration à la main (session « manual » + journal du jour choisi,
    aujourd'hui par défaut). 422 si la durée sort de 1–720 min, si le domaine est inconnu ou
    si la date est illisible ou dans le futur. Renvoie l'état du jour choisi."""
    if saisie.domaine is not None and saisie.domaine not in objectifs_svc.DOMAINES:
        raise HTTPException(422, f"Domaine inconnu : {saisie.domaine!r}.")
    jour = _jour(saisie.date)
    try:
        ajout = concentration_svc.ajouter_manuel(
            commun.now_local(), saisie.minutes, saisie.domaine, jour, saisie.debut
        )
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(422, str(exc)) from exc
    jour = dt.date.fromisoformat(ajout["date"])
    return {
        **_etat_concentration(jour),
        "deja": bool(ajout.get("deja")),
        "accueil": accueil_svc.cartes(commun.today_local()),
    }


@router.get("/concentration/courbe")
def courbe_concentration(jours: int = Query(default=30, ge=7, le=365)) -> dict:
    """Minutes de concentration par jour jusqu'à aujourd'hui (jours sans saisie = 0)."""
    return concentration_svc.courbe(commun.today_local(), jours)
