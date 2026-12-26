"""Routes /api/v1 : page Automatisations (routines, méthodes apprises, demandes d'évolution).

Conventions : voir `src/api/jarvis.py`. Chaque écriture renvoie l'état complet de la page."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.cerveau import automate
from src.database.connection import db_session
from src.repositories import automatisations as depot
from src.services import apprentissage, routines

router = APIRouter(prefix="/automatisations")


class EtapeIn(BaseModel):
    type: Literal["tache", "rappel", "replanifier", "demander"]
    texte: str = Field(default="", max_length=2000)
    dans_jours: int = 0


class RoutineIn(BaseModel):
    nom: str = Field(max_length=500)
    heure: str = Field(max_length=20)
    jours: str = Field(max_length=200)
    condition: str = Field(default="toujours", max_length=50)
    etapes: list[EtapeIn] = Field(max_length=20)


class ActiveIn(BaseModel):
    active: bool


class MethodeMaj(BaseModel):
    """`statut` : accepter ou refuser ; `quand` et `faire` (ensemble) : corriger le texte."""

    statut: Literal["active", "refusee"] | None = None
    quand: str | None = Field(default=None, max_length=2000)
    faire: str | None = Field(default=None, max_length=2000)


class DemandeMaj(BaseModel):
    faite: bool


def _faire(action: Callable | None = None) -> dict:
    """Exécute `action(conn)` puis renvoie l'état de la page."""
    try:
        with db_session() as conn:
            if action:
                action(conn)
            return {
                "routines": [routines.en_clair(r) for r in depot.liste(conn, routines.TABLE)],
                **apprentissage.etat(conn),
            }
    except (routines.RoutineIntrouvable, apprentissage.Introuvable) as exc:
        raise HTTPException(404, str(exc)) from exc
    except (routines.RoutineInvalide, apprentissage.ApprentissageInvalide) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("")
def lire() -> dict:
    return _faire()


@router.post("/routines")
def creer_routine(saisie: RoutineIn) -> dict:
    def creer(conn) -> None:
        if depot.par_cle(conn, routines.TABLE, routines.sans_accents(saisie.nom.strip())):
            raise routines.RoutineInvalide("Une routine de ce nom existe déjà.")
        routines.enregistrer(conn, saisie.model_dump(), commun.now_local())

    return _faire(creer)


@router.patch("/routines/{routine_id}")
def activer_routine(routine_id: int, saisie: ActiveIn) -> dict:
    return _faire(
        lambda conn: routines.activer(conn, routine_id, saisie.active, commun.now_local())
    )


@router.post("/routines/{routine_id}/lancer")
def essayer_routine(routine_id: int) -> dict:
    """« Essayer » : fait les étapes tout de suite, sans regarder l'heure ni la condition."""
    try:
        automate.lancer(routine_id, commun.now_local(), a_la_main=True)
    except routines.RoutineIntrouvable as exc:
        raise HTTPException(404, str(exc)) from exc
    return _faire()


@router.delete("/routines/{routine_id}")
def supprimer_routine(routine_id: int) -> dict:
    return _faire(lambda conn: routines.supprimer(conn, routine_id))


@router.patch("/methodes/{methode_id}")
def modifier_methode(methode_id: int, saisie: MethodeMaj) -> dict:
    def modifier(conn) -> None:
        if saisie.quand is not None or saisie.faire is not None:
            apprentissage.corriger(conn, methode_id, saisie.quand or "", saisie.faire or "")
        if saisie.statut == "active":
            apprentissage.accepter(conn, methode_id)
        elif saisie.statut == "refusee":
            apprentissage.refuser(conn, methode_id)

    return _faire(modifier)


@router.delete("/methodes/{methode_id}")
def oublier_methode(methode_id: int) -> dict:
    return _faire(lambda conn: apprentissage.oublier(conn, "methodes", methode_id))


@router.patch("/demandes/{demande_id}")
def cloturer_demande(demande_id: int, saisie: DemandeMaj) -> dict:
    return _faire(lambda conn: apprentissage.cloturer(conn, demande_id, saisie.faite))


@router.delete("/demandes/{demande_id}")
def supprimer_demande(demande_id: int) -> dict:
    return _faire(lambda conn: apprentissage.oublier(conn, "demandes", demande_id))
