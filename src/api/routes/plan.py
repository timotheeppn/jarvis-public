"""Routes /api/v1 : agenda (Radicale) et plan du jour.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from src.api.routes import commun
from src.api.routes.commun import _jour
from src.database.connection import db_session
from src.services import agenda as agenda_svc
from src.services import journee as journee_svc
from src.services import planificateur

router = APIRouter()


@router.get("/agenda/evenements")
def evenements_agenda(debut: str | None = None, fin: str | None = None) -> dict:
    """Rendez-vous de l'agenda (Radicale) du jour `debut` au jour `fin` inclus (aujourd'hui par
    défaut), 62 jours au plus. Agenda non activé : `actif` faux, liste vide. Serveur injoignable :
    `erreur` renseignée, liste vide (la page s'affiche quand même)."""
    a = _jour(debut)
    b = _jour(fin) if fin else a
    if b < a or (b - a).days > 62:
        raise HTTPException(422, "Période invalide : de 1 à 62 jours, fin après le début.")
    depot = agenda_svc.depot_agenda()
    if depot is None:
        return {"actif": False, "erreur": None, "evenements": []}
    try:
        return {
            "actif": True,
            "erreur": None,
            "evenements": agenda_svc.evenements_entre(depot, a, b),
        }
    except Exception as exc:  # serveur éteint, réseau : l'interface montre « agenda injoignable »
        return {"actif": True, "erreur": str(exc), "evenements": []}


@router.get("/plan")
def plan_du_jour(date: str | None = None) -> dict:
    """Sessions de travail placées par le planificateur ce jour-là (aujourd'hui par défaut)."""
    jour = _jour(date)
    with db_session() as conn:
        creneaux = planificateur.plan(conn, jour)
    return {
        "date": jour.isoformat(),
        "creneaux": creneaux,
        "erreur": None,
        "modifiable": jour >= commun.today_local(),
    }


@router.post("/plan")
def planifier(date: str | None = None) -> dict:
    """(Re)place les tâches ouvertes dans les créneaux libres du jour ; les sessions partent dans
    le Calendrier à l'échange suivant. Un jour passé n'est pas replanifié."""
    jour = _jour(date)
    evenements, erreur = journee_svc.evenements_du_jour(jour)
    with db_session() as conn:
        creneaux = planificateur.planifier(conn, jour, commun.now_local(), evenements)
    return {
        "date": jour.isoformat(),
        "creneaux": creneaux,
        "erreur": erreur,
        "modifiable": jour >= commun.today_local(),
    }


@router.delete("/plan/creneaux/{creneau_id}")
def retirer_creneau(creneau_id: int) -> dict:
    """Retire une session du plan : sa tâche n'est plus placée ce jour-là."""
    with db_session() as conn:
        if not planificateur.retirer(conn, creneau_id):
            raise HTTPException(404, "Session introuvable.")
    return {"ok": True}
