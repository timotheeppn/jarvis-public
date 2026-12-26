"""Épargne de la page Finances, en centimes entiers : livrets et projets.

- **Livrets** : solde saisi à la main (Livret A, LDD…). La DSP2 n'oblige les banques à partager que
  les comptes de paiement : beaucoup ne donnent pas leurs livrets à Enable Banking.
- **Projets** (permis moto, voyage…) : un montant visé, une date et un descriptif facultatifs, et
  les sommes mises de côté (ou reprises) à la main. Le plan (src/services/plan_epargne.py, règles en dur, sans IA)
  prend d'abord sur les livrets au-dessus du seuil, puis ce qui reste chaque mois (revenus −
  frais fixes, src/services/budget.py), et dit **quand** chaque projet sera atteint.

Les montants passent par `budget.centimes_valides` : jamais de float, mêmes bornes que le budget.
"""

from __future__ import annotations

import datetime as dt
import sqlite3

from src.database.connection import db_session
from src.repositories import epargne as depot
from src.services import budget, plan_epargne
from src.services.budget import BudgetInvalide, centimes_valides
from src.services.savoirs import sans_accents

DESCRIPTION_MAX = 500


def mois_restants(aujourd_hui: dt.date, date_cible: dt.date) -> int:
    """Nombre de mois où l'on peut encore mettre de côté avant le mois visé (au moins 1).

    Visé en juin, on est en décembre : décembre à mai, 6 mois. Visé ce mois-ci ou déjà passé : 1.
    """
    ecart = (date_cible.year - aujourd_hui.year) * 12 + date_cible.month - aujourd_hui.month
    return max(ecart, 1)


def par_mois(reste: int, aujourd_hui: dt.date, date_cible: dt.date | None) -> int | None:
    """Centimes à mettre de côté chaque mois (arrondi au-dessus), None sans date, 0 si atteint."""
    if reste <= 0:
        return 0
    if date_cible is None:
        return None
    n = mois_restants(aujourd_hui, date_cible)
    return -(-reste // n)


def _date(texte: str | None) -> str | None:
    if not texte:
        return None
    try:
        return dt.date.fromisoformat(texte).isoformat()
    except ValueError as exc:
        raise BudgetInvalide(f"Date invalide : {texte!r} (format AAAA-MM-JJ).") from exc


def _nom(nom: str, quoi: str) -> str:
    nom = (nom or "").strip()
    if not nom or len(nom) > 60:
        raise BudgetInvalide(f"{quoi} : un nom de 60 caractères au plus.")
    return nom


def _description(texte: str | None) -> str | None:
    texte = (texte or "").strip()
    if len(texte) > DESCRIPTION_MAX:
        raise BudgetInvalide(f"Descriptif : {DESCRIPTION_MAX} caractères au plus.")
    return texte or None


def etat(aujourd_hui: dt.date) -> dict:
    """Livrets, projets en cours avec avancement, effort mensuel et date estimée, la capacité
    d'épargne mensuelle qui sert à l'estimer (revenus d'un mois type − frais fixes prévus, dans
    la limite de l'épargne possible si elle est réglée) et le plan (src/services/plan_epargne.py)."""
    with db_session() as conn:
        epargne_max, seuil = depot.reglages(conn)
        livrets = depot.livrets(conn)
        projets = depot.projets(conn)
        for p in projets:
            p["mouvements"] = depot.mouvements(conn, p["id"])
    revenus, source = budget.revenus_mensuels(aujourd_hui)
    frais = budget.tableau(aujourd_hui.isoformat()[:7], aujourd_hui)["frais_fixes_centimes"]
    reste = revenus - frais
    capacite = reste if epargne_max is None else min(reste, epargne_max)
    le_plan = plan_epargne.plan(
        projets, livrets, seuil, capacite, reste, revenus, frais, aujourd_hui
    )
    for p in projets:
        cible = dt.date.fromisoformat(p["date_cible"]) if p["date_cible"] else None
        p["par_mois_centimes"] = par_mois(p["reste_centimes"], aujourd_hui, cible)
        p["mois_restants"] = mois_restants(aujourd_hui, cible) if cible else None
    return {
        "revenus_mensuels_centimes": revenus,
        "source_revenus": source,
        "frais_fixes_centimes": frais,
        "reste_apres_frais_centimes": reste,
        "epargne_max_centimes": epargne_max,
        "capacite_mensuelle_centimes": capacite,
        "livrets": livrets,
        "total_livrets_centimes": sum(x["solde_centimes"] for x in livrets),
        "projets": projets,
        "total_projets_centimes": sum(max(p["mis_de_cote_centimes"], 0) for p in projets),
        "effort_mensuel_centimes": sum(p["par_mois_centimes"] or 0 for p in projets),
        "plan": le_plan,
    }


def regler_seuil(centimes: int) -> None:
    """Seuil des livrets : sous ce montant on ne touche plus à l'épargne (0 permis)."""
    centimes = centimes_valides(centimes, "Seuil", zero_permis=True)
    with db_session() as conn:
        depot.regler_seuil(conn, centimes)


def regler_epargne_max(centimes: int | None) -> None:
    """Épargne possible par mois ; None : pas de limite (tout ce qui reste après les frais)."""
    if centimes is not None:
        centimes = centimes_valides(centimes, "Épargne possible", zero_permis=True)
    with db_session() as conn:
        depot.regler_epargne_max(conn, centimes)


def regler_livret(nom: str, solde_centimes: int, aujourd_hui: dt.date) -> None:
    """Crée le livret ou met son solde à jour (0 permis : livret vidé)."""
    solde = centimes_valides(solde_centimes, "Solde", zero_permis=True)
    with db_session() as conn:
        depot.regler_livret(conn, _nom(nom, "Livret"), solde, aujourd_hui.isoformat())


def trouver_livret(conn: sqlite3.Connection, nom: str) -> dict | None:
    """Livret nommé dans la discussion : même nom sans casse ni accents, sinon seul livret du même
    type (« LDD » pour « LDDS Banque »)."""
    tous, cle = depot.livrets(conn), sans_accents(nom).casefold().strip()
    exact = [x for x in tous if sans_accents(x["nom"]).casefold().strip() == cle]
    type_ = plan_epargne.type_livret(nom)
    proches = [x for x in tous if type_ and plan_epargne.type_livret(x["nom"]) == type_]
    return next((liste[0] for liste in (exact, proches) if len(liste) == 1), None)


def bouger_livret(
    conn: sqlite3.Connection, nom: str, operation: str, montant: int, aujourd_hui: dt.date
) -> tuple[str, int | None, int]:
    """Livret changé depuis la discussion (dans sa transaction) : `ajout`, `retrait`, ou `solde`
    (le nouveau solde, qui crée le livret au besoin). Renvoie (nom, solde avant, solde après)."""
    livret = trouver_livret(conn, nom)
    avant = livret["solde_centimes"] if livret else None
    if operation == "solde":
        apres = centimes_valides(montant, "Solde", zero_permis=True)
    elif avant is None:
        raise BudgetInvalide("je ne connais pas ce livret : dis-moi d'abord son solde actuel.")
    else:
        centimes_valides(montant, "Montant")
        apres = avant + montant if operation == "ajout" else avant - montant
        if apres < 0:
            raise BudgetInvalide(f"il n'y a que {plan_epargne.eur(avant)} dessus dans Jarvis.")
        centimes_valides(apres, "Solde", zero_permis=True)
    nom = livret["nom"] if livret else _nom(nom, "Livret")
    depot.regler_livret(conn, nom, apres, aujourd_hui.isoformat())
    return nom, avant, apres


def supprimer_livret(livret_id: int) -> bool:
    with db_session() as conn:
        return depot.supprimer_livret(conn, livret_id)


def creer_projet(
    nom: str,
    cible_centimes: int,
    date_cible: str | None,
    aujourd_hui: dt.date,
    description: str | None = None,
) -> int:
    with db_session() as conn:
        return _creer(conn, nom, cible_centimes, date_cible, aujourd_hui, description)


def _creer(
    conn: sqlite3.Connection,
    nom: str,
    cible_centimes: int,
    date_cible: str | None,
    aujourd_hui: dt.date,
    description: str | None,
) -> int:
    return depot.creer_projet(
        conn,
        _nom(nom, "Projet"),
        centimes_valides(cible_centimes, "Montant visé"),
        _date(date_cible),
        aujourd_hui.isoformat(),
        _description(description),
    )


def noter_projet(
    conn: sqlite3.Connection, projet_id: int | None, champs: dict, aujourd_hui: dt.date
) -> tuple[dict, str | None]:
    """Projet demandé dans la discussion (dans sa transaction) : crée, ou complète le projet en
    cours visé par `projet_id`, sinon par son nom. `champs` ne contient que ce qui a été dit :
    le reste ne change pas. Renvoie (projet, « ajouté » | « modifié » | None si rien à changer)."""
    en_cours = depot.projets(conn)
    if projet_id is not None:
        projet = next((p for p in en_cours if p["id"] == projet_id), None)
        if projet is None:
            raise BudgetInvalide("projet à modifier introuvable.")
    else:
        nom = _nom(champs.get("nom", ""), "Projet").casefold()
        projet = next((p for p in en_cours if p["nom"].casefold() == nom), None)
        champs = champs if projet is None else {k: v for k, v in champs.items() if k != "nom"}
    if projet is None:
        if "cible_centimes" not in champs:
            raise BudgetInvalide("il me faut un montant, même approximatif.")
        projet_id = _creer(
            conn,
            champs["nom"],
            champs["cible_centimes"],
            champs.get("date_cible"),
            aujourd_hui,
            champs.get("description"),
        )
        return dict(depot.projet(conn, projet_id)), "ajouté"
    changes = {k: v for k, v in _propres(champs).items() if v != projet[k]}
    depot.modifier_projet(conn, projet["id"], changes)
    return {**projet, **changes}, "modifié" if changes else None


def _propres(champs: dict) -> dict:
    """Champs d'un projet vérifiés, prêts à être écrits ; BudgetInvalide sinon."""
    propres: dict = {}
    if "nom" in champs:
        propres["nom"] = _nom(champs["nom"], "Projet")
    if "cible_centimes" in champs:
        propres["cible_centimes"] = centimes_valides(champs["cible_centimes"], "Montant visé")
    if "date_cible" in champs:
        propres["date_cible"] = _date(champs["date_cible"])
    if "archive" in champs:
        propres["archive"] = int(bool(champs["archive"]))
    if "description" in champs:
        propres["description"] = _description(champs["description"])
    return propres


def modifier_projet(projet_id: int, champs: dict) -> bool:
    """Renomme, change le montant visé, la date ou le descriptif, ou archive (projet fini ou
    abandonné)."""
    propres = _propres(champs)
    with db_session() as conn:
        if depot.projet(conn, projet_id) is None:
            return False
        depot.modifier_projet(conn, projet_id, propres)
    return True


def supprimer_projet(projet_id: int) -> bool:
    with db_session() as conn:
        return depot.supprimer_projet(conn, projet_id)


def mettre_de_cote(
    projet_id: int, montant_centimes: int, note: str | None, aujourd_hui: dt.date
) -> bool:
    """Ajoute (montant > 0) ou reprend (montant < 0) une somme sur un projet ; False s'il
    n'existe pas."""
    if not isinstance(montant_centimes, int) or isinstance(montant_centimes, bool):
        raise BudgetInvalide("Montant : un nombre entier de centimes est attendu.")
    centimes_valides(abs(montant_centimes), "Montant")
    with db_session() as conn:
        if depot.projet(conn, projet_id) is None:
            return False
        depot.ajouter_mouvement(
            conn,
            projet_id,
            aujourd_hui.isoformat(),
            montant_centimes,
            (note or "").strip()[:120] or None,
        )
    return True
