"""Routes /api/v1 : suivis libres, les champs créés par Tim (src/services/suivis.py).

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import _jour
from src.database.connection import db_session
from src.services import suivis as suivis_svc

router = APIRouter()


class SuiviIn(BaseModel):
    nom: str = Field(max_length=500)
    genre: Literal["nombre", "duree", "oui_non", "texte"]
    unite: str | None = Field(default=None, max_length=500)


class ValeursIn(BaseModel):
    """Valeurs telles que tapées, par id de suivi ; vide : efface. Un suivi absent ne change pas."""

    valeurs: dict[int, str] = Field(max_length=100)


def _faire(action, date: str | None) -> dict:
    """Exécute `action(conn)` puis renvoie l'état du jour ; tout ou rien si une valeur est refusée."""
    jour = _jour(date)
    try:
        with db_session() as conn:
            action(conn)
            return suivis_svc.etat(conn, jour)
    except suivis_svc.SuiviIntrouvable as exc:
        raise HTTPException(404, str(exc)) from exc
    except suivis_svc.SuiviInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/suivis")
def lire(date: str | None = Query(default=None)) -> dict:
    return _faire(lambda conn: None, date)


@router.post("/suivis")
def creer(saisie: SuiviIn, date: str | None = Query(default=None)) -> dict:
    """Crée un suivi, ou relance celui du même nom avec son historique."""
    return _faire(
        lambda conn: suivis_svc.creer(
            conn, saisie.nom, saisie.genre, saisie.unite, commun.today_local()
        ),
        date,
    )


@router.delete("/suivis/{suivi_id}")
def arreter(suivi_id: int, date: str | None = Query(default=None)) -> dict:
    """Arrête un suivi : caché, ses valeurs restent."""
    return _faire(lambda conn: suivis_svc.arreter(conn, suivi_id), date)


@router.put("/suivis/valeurs/{date}")
def noter(date: str, saisie: ValeursIn) -> dict:
    jour = _jour(date)

    def ecrire(conn) -> None:
        for suivi_id, brut in saisie.valeurs.items():
            suivis_svc.noter(conn, suivi_id, jour, brut)

    return _faire(ecrire, date)
