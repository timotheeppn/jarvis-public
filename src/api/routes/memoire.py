"""Routes /api/v1 : page « Ce que Jarvis sait » (faits, façons de faire, règles, documents).

Conventions : voir `src/api/jarvis.py`. Chaque écriture renvoie l'état complet de la page."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.cerveau import regles
from src.core import methode
from src.database.connection import db_session
from src.services import apprentissage, habitudes

router = APIRouter(prefix="/memoire")


class FaitIn(BaseModel):
    texte: str = Field(max_length=1000)


class FaitMaj(BaseModel):
    """`statut` : accepter ou refuser ; `texte` : corriger."""

    statut: Literal["active", "refusee"] | None = None
    texte: str | None = Field(default=None, max_length=1000)


class MethodeMaj(BaseModel):
    """`statut` : accepter ou refuser ; `quand` et `faire` (ensemble) : corriger le texte."""

    statut: Literal["active", "refusee"] | None = None
    quand: str | None = Field(default=None, max_length=2000)
    faire: str | None = Field(default=None, max_length=2000)


class ReglageIn(BaseModel):
    valeur: str = Field(max_length=20)  # vide : valeur par défaut


def _faire(action: Callable | None = None) -> dict:
    """Exécute `action(conn)` puis renvoie l'état de la page."""
    try:
        with db_session() as conn:
            if action:
                action(conn)
            return {
                "faits": apprentissage.connus(conn, "faits"),
                "methodes": apprentissage.connus(conn, "methodes"),
                "proposees": habitudes.proposees(conn),
                "reglages": regles.reglages(conn),
                "regles": [
                    {"code": r.code, "nom": r.nom, "quand": r.quand, "alors": r.alors}
                    for r in regles.REGLES
                ],
                "documents": [{"titre": t, "texte": x} for t, x in methode.documents()],
            }
    except apprentissage.Introuvable as exc:
        raise HTTPException(404, str(exc)) from exc
    except (apprentissage.ApprentissageInvalide, regles.ReglageInvalide) as exc:
        raise HTTPException(422, str(exc)) from exc


def _statut(conn, table: str, ligne_id: int, statut: str | None) -> None:
    if statut == "active":
        apprentissage.accepter(conn, ligne_id, table)
    elif statut == "refusee":
        apprentissage.refuser(conn, ligne_id, table)


@router.get("")
def lire() -> dict:
    return _faire()


@router.post("/faits")
def ajouter_fait(saisie: FaitIn) -> dict:
    return _faire(lambda conn: apprentissage.retenir(conn, saisie.texte, commun.today_local()))


@router.patch("/faits/{fait_id}")
def modifier_fait(fait_id: int, saisie: FaitMaj) -> dict:
    def modifier(conn) -> None:
        if saisie.texte is not None:
            apprentissage.corriger_fait(conn, fait_id, saisie.texte)
        _statut(conn, "faits", fait_id, saisie.statut)

    return _faire(modifier)


@router.delete("/faits/{fait_id}")
def oublier_fait(fait_id: int) -> dict:
    return _faire(lambda conn: apprentissage.oublier(conn, "faits", fait_id))


@router.patch("/methodes/{methode_id}")
def modifier_methode(methode_id: int, saisie: MethodeMaj) -> dict:
    def modifier(conn) -> None:
        if saisie.quand is not None or saisie.faire is not None:
            apprentissage.corriger(conn, methode_id, saisie.quand or "", saisie.faire or "")
        _statut(conn, "methodes", methode_id, saisie.statut)

    return _faire(modifier)


@router.delete("/methodes/{methode_id}")
def oublier_methode(methode_id: int) -> dict:
    return _faire(lambda conn: apprentissage.oublier(conn, "methodes", methode_id))


@router.put("/reglages/{cle}")
def regler(cle: str, saisie: ReglageIn) -> dict:
    """Change une règle. 422 si la règle ou la valeur n'est pas valide."""
    return _faire(lambda conn: regles.regler(conn, cle, saisie.valeur))
