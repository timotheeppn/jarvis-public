"""Routes /api/v1 : finances et budget (centimes entiers).

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import _jour
from src.services import budget as budget_svc

router = APIRouter()


class DepenseIn(BaseModel):
    """Dépense en **centimes entiers**. Un nombre à virgule est refusé (422) : jamais de float
    pour de l'argent, la conversion « 12,50 » → 1250 est faite côté interface.
    """

    date: str | None = Field(default=None, max_length=500)
    montant_centimes: int
    categorie_id: int
    libelle: str | None = Field(default=None, max_length=200)


class CategorieIn(BaseModel):
    nom: str = Field(min_length=1, max_length=60)
    plafond_centimes: int = 0


class CategorieMaj(BaseModel):
    plafond_centimes: int | None = None
    actif: bool | None = None


class MoisIn(BaseModel):
    """Revenus et objectif d'épargne d'un mois, en centimes entiers (0 autorisé)."""

    revenus_centimes: int = 0
    objectif_epargne_centimes: int = 0


def _budget(action, *args):
    """Traduit les erreurs de saisie du budget en 422."""
    try:
        return action(*args)
    except budget_svc.BudgetInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


def _tableau_budget(mois: str | None = None) -> dict:
    """Tableau du mois demandé (mois courant par défaut)."""
    jour = commun.today_local()
    return _budget(budget_svc.tableau, mois or jour.isoformat()[:7], jour)


@router.get("/finances")
def finances(mois: str | None = Query(default=None)) -> dict:
    """Budget d'un mois (AAAA-MM) : catégories avec reste, dépenses, revenus, épargne."""
    return _tableau_budget(mois)


@router.post("/finances/depenses", status_code=201)
def ajouter_depense(saisie: DepenseIn) -> dict:
    """Ajoute une dépense et renvoie le tableau **du mois de la dépense** (pas forcément le mois
    affiché), pour que l'interface montre la dépense qu'on vient de saisir.
    """
    jour = _jour(saisie.date)
    _budget(
        budget_svc.ajouter_depense,
        jour.isoformat(),
        saisie.montant_centimes,
        saisie.categorie_id,
        saisie.libelle,
    )
    return _tableau_budget(jour.isoformat()[:7])


@router.delete("/finances/depenses/{depense_id}")
def supprimer_depense(depense_id: int, mois: str | None = Query(default=None)) -> dict:
    """Supprime une dépense ; `mois` choisit le tableau renvoyé."""
    if not budget_svc.supprimer_depense(depense_id):
        raise HTTPException(404, "Dépense introuvable")
    return _tableau_budget(mois)


@router.post("/finances/categories", status_code=201)
def ajouter_categorie(saisie: CategorieIn, mois: str | None = Query(default=None)) -> dict:
    """Ajoute une catégorie, ou réactive une catégorie masquée du même nom."""
    _budget(budget_svc.ajouter_categorie, saisie.nom, saisie.plafond_centimes)
    return _tableau_budget(mois)


@router.patch("/finances/categories/{categorie_id}")
def modifier_categorie(
    categorie_id: int, saisie: CategorieMaj, mois: str | None = Query(default=None)
) -> dict:
    """Change le plafond mensuel (centimes) ou masque / réaffiche une catégorie."""
    if not _budget(
        budget_svc.modifier_categorie, categorie_id, saisie.plafond_centimes, saisie.actif
    ):
        raise HTTPException(404, "Catégorie introuvable")
    return _tableau_budget(mois)


@router.put("/finances/mois/{mois}")
def regler_mois(mois: str, saisie: MoisIn) -> dict:
    """Enregistre les revenus et l'objectif d'épargne d'un mois (création ou mise à jour)."""
    _budget(budget_svc.regler_mois, mois, saisie.revenus_centimes, saisie.objectif_epargne_centimes)
    return _tableau_budget(mois)
