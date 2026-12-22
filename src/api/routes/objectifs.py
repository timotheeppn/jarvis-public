"""Routes /api/v1 : objectifs et tâches.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import TacheMaj, _ou_404, _ou_422
from src.services import objectifs as objectifs_svc

router = APIRouter()


class ObjectifIn(BaseModel):
    """Création d'un objectif. Le domaine est vérifié par le service (`objectifs.DOMAINES`)
    pour renvoyer un message en français plutôt qu'une erreur de schéma.
    """

    titre: str = Field(min_length=1, max_length=200)
    domaine: str = Field(max_length=500)
    date_cible: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=2000)

    mesure: str | None = Field(
        default=None, max_length=500
    )  # objectif mesuré automatiquement (voir services.mesures)
    cible: float | None = None


class ObjectifMaj(BaseModel):
    """Modification partielle : seuls les champs envoyés sont pris en compte (`exclude_unset`)."""

    titre: str | None = Field(default=None, min_length=1, max_length=200)
    domaine: str | None = Field(default=None, max_length=500)
    date_cible: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=2000)
    statut: str | None = Field(default=None, max_length=500)

    mesure: str | None = Field(
        default=None, max_length=500
    )  # objectif mesuré automatiquement (voir services.mesures)
    cible: float | None = None


class TacheIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    date_echeance: str | None = Field(default=None, max_length=500)


@router.get("/objectifs")
def objectifs() -> dict:
    """Objectifs non abandonnés, avec avancement et état (ok / retard / depasse) calculés par
    les mêmes règles que le compagnon, et les domaines proposés (sans ceux des pages cachées)."""
    liste = objectifs_svc.liste_jarvis(commun.today_local())
    return {"domaines": objectifs_svc.domaines_visibles(liste), "objectifs": liste}


@router.post("/objectifs", status_code=201)
def creer_objectif(saisie: ObjectifIn) -> dict:
    """Crée un objectif et le renvoie tel que listé (avec avancement). 422 si invalide."""
    oid = _ou_422(
        objectifs_svc.creer_jarvis,
        saisie.titre,
        saisie.domaine,
        saisie.date_cible,
        saisie.description,
        saisie.mesure,
        saisie.cible,
    )
    return next(o for o in objectifs_svc.liste_jarvis(commun.today_local()) if o["id"] == oid)


@router.patch("/objectifs/{objectif_id}")
def modifier_objectif(objectif_id: int, saisie: ObjectifMaj) -> dict:
    """Modifie un objectif. Un objectif passé à « abandonne » n'est plus listé : on renvoie
    alors un résumé minimal plutôt qu'une 404 trompeuse. 404 si l'id n'existe pas.
    """
    champs = saisie.model_dump(exclude_unset=True)
    _ou_404(_ou_422(objectifs_svc.modifier_jarvis, objectif_id, champs), "Objectif")
    return next(
        (o for o in objectifs_svc.liste_jarvis(commun.today_local()) if o["id"] == objectif_id),
        {"id": objectif_id, "statut": "abandonne"},
    )


@router.get("/objectifs/{objectif_id}/taches")
def taches(objectif_id: int) -> dict:
    """Tâches non annulées d'un objectif. 404 si l'objectif n'existe pas."""
    return {"taches": _ou_404(objectifs_svc.taches_jarvis(objectif_id), "Objectif")}


@router.post("/objectifs/{objectif_id}/taches", status_code=201)
def creer_tache(objectif_id: int, saisie: TacheIn) -> dict:
    """Ajoute une tâche (échéance facultative) ; elle alimente les « tâches du jour »."""
    return _ou_404(
        _ou_422(objectifs_svc.creer_tache_jarvis, objectif_id, saisie.titre, saisie.date_echeance),
        "Objectif",
    )


@router.get("/taches")
def taches_libres() -> dict:
    """Tâches rattachées à aucun objectif : celles de la note du jour, devoirs et examens."""
    return {"taches": objectifs_svc.taches_libres()}


@router.post("/taches", status_code=201)
def creer_tache_libre(saisie: TacheIn) -> dict:
    """Ajoute une tâche hors objectif (échéance facultative). 422 si invalide."""
    return _ou_422(objectifs_svc.creer_tache_libre, saisie.titre, saisie.date_echeance)


@router.patch("/taches/{tache_id}")
def maj_tache(tache_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche une tâche (ou la restaure si elle avait été supprimée), change son échéance."""
    modifs = saisie.model_dump(exclude_unset=True)
    return _ou_404(
        _ou_422(
            objectifs_svc.maj_tache_jarvis,
            tache_id,
            modifs.get("fait"),
            modifs.get("date_echeance"),
            "date_echeance" in modifs,
        ),
        "Tâche",
    )


@router.delete("/taches/{tache_id}")
def supprimer_tache(tache_id: int) -> dict:
    """Renvoie la tâche telle qu'avant la suppression : PATCH {fait} la restaure."""
    return _ou_404(objectifs_svc.supprimer_tache_jarvis(tache_id), "Tâche")
