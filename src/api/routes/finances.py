"""Routes /api/v1 : finances et budget (centimes entiers).

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.services import banque as banque_svc
from src.services import budget as budget_svc
from src.services import epargne as epargne_svc

router = APIRouter()


class CategorieIn(BaseModel):
    nom: str = Field(min_length=1, max_length=60)
    plafond_centimes: int = 0


class CategorieMaj(BaseModel):
    plafond_centimes: int | None = None
    actif: bool | None = None


class LigneIn(BaseModel):
    """Ligne de revenu (`categorie_id` absent) ou détail d'un frais fixe, en centimes entiers."""

    categorie_id: int | None = None
    nom: str = Field(min_length=1, max_length=60)
    montant_centimes: int = 0


class LigneMaj(BaseModel):
    nom: str | None = Field(default=None, max_length=60)
    montant_centimes: int | None = None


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
    """Budget d'un mois (AAAA-MM) : revenus et dépenses lus à la banque, revenus prévus et frais
    fixes détaillés en lignes, reste du mois."""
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


@router.post("/finances/lignes", status_code=201)
def ajouter_ligne(saisie: LigneIn, mois: str | None = Query(default=None)) -> dict:
    """Ajoute un revenu (salaire, aides…) ou une ligne à un frais fixe (loyer, Canal+…)."""
    _budget(budget_svc.ajouter_ligne, saisie.categorie_id, saisie.nom, saisie.montant_centimes)
    return _tableau_budget(mois)


@router.patch("/finances/lignes/{ligne_id}")
def modifier_ligne(ligne_id: int, saisie: LigneMaj, mois: str | None = Query(default=None)) -> dict:
    """Renomme une ligne ou change son montant mensuel."""
    if not _budget(budget_svc.modifier_ligne, ligne_id, saisie.nom, saisie.montant_centimes):
        raise HTTPException(404, "Ligne introuvable")
    return _tableau_budget(mois)


@router.delete("/finances/lignes/{ligne_id}")
def supprimer_ligne(ligne_id: int, mois: str | None = Query(default=None)) -> dict:
    if not budget_svc.supprimer_ligne(ligne_id):
        raise HTTPException(404, "Ligne introuvable")
    return _tableau_budget(mois)


# ── Banque (Enable Banking, lecture seule) ────────────────────────────────────


class ConnexionIn(BaseModel):
    banque: str = Field(min_length=1, max_length=120)
    pays: str = Field(default="FR", pattern=r"^[A-Z]{2}$")


class RetourIn(BaseModel):
    code: str = Field(min_length=1, max_length=2000)
    etat: str = Field(min_length=1, max_length=200)


class IgnorerIn(BaseModel):
    ignoree: bool = True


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
    """Comptes reliés et leurs soldes (ou `configuree: false`)."""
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


@router.post("/finances/banque/transactions/{transaction_id}/ignorer")
def ignorer(transaction_id: int, saisie: IgnorerIn, mois: str | None = Query(default=None)) -> dict:
    """Ni dépense ni revenu (virement vers un livret…), ou l'inverse : renvoie le tableau du mois."""
    _banque(banque_svc.ignorer, transaction_id, saisie.ignoree)
    return _tableau_budget(mois)


# ── Épargne : livrets et projets ──────────────────────────────────────────────


class LivretIn(BaseModel):
    nom: str = Field(min_length=1, max_length=60)
    solde_centimes: int


class ProjetIn(BaseModel):
    nom: str = Field(min_length=1, max_length=60)
    cible_centimes: int
    date_cible: str | None = Field(default=None, max_length=10)
    description: str | None = Field(default=None, max_length=epargne_svc.DESCRIPTION_MAX)


class ProjetMaj(BaseModel):
    nom: str | None = Field(default=None, max_length=60)
    cible_centimes: int | None = None
    date_cible: str | None = Field(default=None, max_length=10)
    archive: bool | None = None
    description: str | None = Field(default=None, max_length=epargne_svc.DESCRIPTION_MAX)


class EpargneMaxIn(BaseModel):
    """Épargne possible par mois en centimes ; null : pas de limite."""

    max_mensuel_centimes: int | None = None


class SeuilIn(BaseModel):
    """Seuil des livrets en centimes : sous ce montant on ne touche plus à l'épargne."""

    seuil_centimes: int


class MouvementIn(BaseModel):
    """Somme mise de côté (positive) ou reprise (négative), en centimes entiers."""

    montant_centimes: int
    note: str | None = Field(default=None, max_length=120)


def _epargne() -> dict:
    return epargne_svc.etat(commun.today_local())


@router.get("/finances/epargne")
def epargne() -> dict:
    """Livrets (soldes saisis), projets avec avancement et somme à mettre de côté par mois."""
    return _epargne()


@router.put("/finances/epargne/max")
def regler_epargne_max(saisie: EpargneMaxIn) -> dict:
    """Règle le maximum mis de côté chaque mois pour les projets (null : pas de limite)."""
    _budget(epargne_svc.regler_epargne_max, saisie.max_mensuel_centimes)
    return _epargne()


@router.put("/finances/epargne/seuil")
def regler_seuil(saisie: SeuilIn) -> dict:
    """Règle le seuil des livrets (ce qui dépasse finance les projets)."""
    _budget(epargne_svc.regler_seuil, saisie.seuil_centimes)
    return _epargne()


@router.put("/finances/epargne/livrets")
def regler_livret(saisie: LivretIn) -> dict:
    """Crée un livret ou met son solde à jour (même nom = même livret)."""
    _budget(epargne_svc.regler_livret, saisie.nom, saisie.solde_centimes, commun.today_local())
    return _epargne()


@router.delete("/finances/epargne/livrets/{livret_id}")
def supprimer_livret(livret_id: int) -> dict:
    if not epargne_svc.supprimer_livret(livret_id):
        raise HTTPException(404, "Livret introuvable")
    return _epargne()


@router.post("/finances/epargne/projets", status_code=201)
def creer_projet(saisie: ProjetIn) -> dict:
    """Nouveau projet : nom, montant visé, date et descriptif facultatifs."""
    _budget(
        epargne_svc.creer_projet,
        saisie.nom,
        saisie.cible_centimes,
        saisie.date_cible,
        commun.today_local(),
        saisie.description,
    )
    return _epargne()


@router.patch("/finances/epargne/projets/{projet_id}")
def modifier_projet(projet_id: int, saisie: ProjetMaj) -> dict:
    """Renomme, change le montant, la date ou le descriptif (null : sans), ou archive le projet."""
    if not _budget(epargne_svc.modifier_projet, projet_id, saisie.model_dump(exclude_unset=True)):
        raise HTTPException(404, "Projet introuvable")
    return _epargne()


@router.delete("/finances/epargne/projets/{projet_id}")
def supprimer_projet(projet_id: int) -> dict:
    """Supprime le projet et ses mouvements (pour un projet fini, préférer l'archiver)."""
    if not epargne_svc.supprimer_projet(projet_id):
        raise HTTPException(404, "Projet introuvable")
    return _epargne()


@router.post("/finances/epargne/projets/{projet_id}/mouvements")
def mettre_de_cote(projet_id: int, saisie: MouvementIn) -> dict:
    """Met de côté (montant > 0) ou reprend (montant < 0) une somme sur le projet."""
    if not _budget(
        epargne_svc.mettre_de_cote,
        projet_id,
        saisie.montant_centimes,
        saisie.note,
        commun.today_local(),
    ):
        raise HTTPException(404, "Projet introuvable")
    return _epargne()
