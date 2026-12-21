"""Routes /api/v1 : finances et budget (centimes entiers).

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import _jour
from src.services import banque as banque_svc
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


# ── Banque (Enable Banking, lecture seule) ────────────────────────────────────


class ConnexionIn(BaseModel):
    banque: str = Field(min_length=1, max_length=120)
    pays: str = Field(default="FR", pattern=r"^[A-Z]{2}$")


class RetourIn(BaseModel):
    code: str = Field(min_length=1, max_length=2000)
    etat: str = Field(min_length=1, max_length=200)


class ClasserIn(BaseModel):
    categorie_id: int


def _banque(action, *args):
    """Traduit les erreurs de la banque : 409 non configurée ou relève en cours, 502 refus de la
    banque ou d'Enable Banking, 404 introuvable, 422 saisie."""
    try:
        return action(*args)
    except banque_svc.BanqueNonConfiguree as exc:
        raise HTTPException(409, str(exc)) from exc
    except banque_svc.ReleveEnCours as exc:
        raise HTTPException(409, str(exc)) from exc
    except banque_svc.BanqueErreur as exc:
        raise HTTPException(502, str(exc)) from exc
    except budget_svc.BudgetInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(404, "Introuvable") from exc


@router.get("/finances/banque")
def banque() -> dict:
    """Comptes reliés, soldes, débits à classer (ou `configuree: false`)."""
    return banque_svc.etat_banque()


@router.get("/finances/banque/banques")
def banques(pays: str = Query(default="FR", pattern=r"^[A-Z]{2}$")) -> dict:
    """Banques disponibles chez Enable Banking pour ce pays."""
    return {"banques": _banque(banque_svc.banques, pays)}


@router.post("/finances/banque/connexions")
def connecter(saisie: ConnexionIn) -> dict:
    """Adresse de la banque où donner son accord (la page y envoie le navigateur)."""
    return {"url": _banque(banque_svc.connecter, saisie.banque, saisie.pays)}


@router.post("/finances/banque/retour")
def retour(saisie: RetourIn) -> dict:
    """Retour de la banque (code et état reçus par la page Finances) : comptes reliés."""
    return _banque(banque_svc.finir_connexion, saisie.code, saisie.etat)


@router.post("/finances/banque/relever")
def relever() -> dict:
    """Lit tout de suite soldes et transactions (sinon deux fois par jour)."""
    bilan = _banque(banque_svc.relever)
    return {**banque_svc.etat_banque(), "bilan": dict(bilan)}


@router.delete("/finances/banque/connexions/{connexion_id}")
def deconnecter(connexion_id: int) -> dict:
    """Retire l'accès à cette banque ; les opérations déjà lues restent."""
    return _banque(banque_svc.deconnecter, connexion_id)


@router.post("/finances/banque/transactions/{transaction_id}/classer")
def classer(transaction_id: int, saisie: ClasserIn) -> dict:
    """Le débit devient une dépense de la catégorie ; ce marchand y ira tout seul ensuite."""
    return _banque(banque_svc.classer, transaction_id, saisie.categorie_id)


@router.post("/finances/banque/transactions/{transaction_id}/ignorer")
def ignorer(transaction_id: int) -> dict:
    """Ce débit n'est pas une dépense du budget (virement entre ses comptes…)."""
    return _banque(banque_svc.ignorer, transaction_id)
