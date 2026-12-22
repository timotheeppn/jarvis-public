"""Épargne de la page Finances, en centimes entiers : livrets et projets.

- **Livrets** : solde saisi à la main (Livret A, LDD…). La DSP2 n'oblige les banques à partager que
  les comptes de paiement : beaucoup ne donnent pas leurs livrets à Enable Banking.
- **Projets** (permis moto, voyage…) : un montant visé, une date facultative, et les sommes mises
  de côté (ou reprises) à la main. Jarvis calcule combien mettre de côté par mois pour tenir la
  date, et surtout **quand** chaque projet sera atteint avec ce qui reste chaque mois
  (revenus − frais fixes, src/services/budget.py), les projets étant financés l'un après l'autre.

Les montants passent par `budget.centimes_valides` : jamais de float, mêmes bornes que le budget.
"""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.repositories import epargne as depot
from src.services import budget
from src.services.budget import BudgetInvalide, centimes_valides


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


def _plus_mois(jour: dt.date, n: int) -> str:
    """Mois AAAA-MM, n mois après celui de `jour`."""
    m = jour.month - 1 + n
    return f"{jour.year + m // 12:04d}-{m % 12 + 1:02d}"


def projeter(projets: list[dict], capacite: int, aujourd_hui: dt.date) -> None:
    """Ajoute à chaque projet `atteint_le` (mois AAAA-MM) et `mois_pour_atteindre`, en versant
    `capacite` centimes par mois au premier projet non atteint, puis au suivant (dans l'ordre
    donné : date visée la plus proche d'abord). Ce mois-ci compte comme premier versement.
    Sans capacité (frais ≥ revenus), aucun projet non atteint n'a de date. `en_retard` : la date
    estimée dépasse le mois visé."""
    cumul = 0
    for p in projets:
        reste = max(p["cible_centimes"] - p["mis_de_cote_centimes"], 0)
        if reste == 0:
            p["mois_pour_atteindre"], p["atteint_le"] = 0, aujourd_hui.isoformat()[:7]
        elif capacite <= 0:
            p["mois_pour_atteindre"] = p["atteint_le"] = None
        else:
            cumul += reste
            n = -(-cumul // capacite)
            p["mois_pour_atteindre"], p["atteint_le"] = n, _plus_mois(aujourd_hui, n - 1)
        p["en_retard"] = bool(
            p["date_cible"] and (p["atteint_le"] is None or p["atteint_le"] > p["date_cible"][:7])
        )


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


def etat(aujourd_hui: dt.date) -> dict:
    """Livrets, projets en cours avec avancement, effort mensuel et date estimée, et la capacité
    d'épargne mensuelle (revenus d'un mois type − frais fixes prévus) qui sert à l'estimer."""
    with db_session() as conn:
        livrets = depot.livrets(conn)
        projets = depot.projets(conn)
        for p in projets:
            p["mouvements"] = depot.mouvements(conn, p["id"])
    for p in projets:
        reste = p["cible_centimes"] - p["mis_de_cote_centimes"]
        cible = dt.date.fromisoformat(p["date_cible"]) if p["date_cible"] else None
        p["reste_centimes"] = max(reste, 0)
        p["par_mois_centimes"] = par_mois(reste, aujourd_hui, cible)
        p["mois_restants"] = mois_restants(aujourd_hui, cible) if cible else None
    revenus, source = budget.revenus_mensuels(aujourd_hui)
    frais = budget.tableau(aujourd_hui.isoformat()[:7], aujourd_hui)["frais_fixes_centimes"]
    capacite = revenus - frais
    projeter(projets, capacite, aujourd_hui)
    return {
        "revenus_mensuels_centimes": revenus,
        "source_revenus": source,
        "frais_fixes_centimes": frais,
        "capacite_mensuelle_centimes": capacite,
        "livrets": livrets,
        "total_livrets_centimes": sum(x["solde_centimes"] for x in livrets),
        "projets": projets,
        "total_projets_centimes": sum(max(p["mis_de_cote_centimes"], 0) for p in projets),
        "effort_mensuel_centimes": sum(p["par_mois_centimes"] or 0 for p in projets),
    }


def regler_livret(nom: str, solde_centimes: int, aujourd_hui: dt.date) -> None:
    """Crée le livret ou met son solde à jour (0 permis : livret vidé)."""
    solde = centimes_valides(solde_centimes, "Solde", zero_permis=True)
    with db_session() as conn:
        depot.regler_livret(conn, _nom(nom, "Livret"), solde, aujourd_hui.isoformat())


def supprimer_livret(livret_id: int) -> bool:
    with db_session() as conn:
        return depot.supprimer_livret(conn, livret_id)


def creer_projet(
    nom: str, cible_centimes: int, date_cible: str | None, aujourd_hui: dt.date
) -> int:
    cible = centimes_valides(cible_centimes, "Montant visé")
    with db_session() as conn:
        return depot.creer_projet(
            conn, _nom(nom, "Projet"), cible, _date(date_cible), aujourd_hui.isoformat()
        )


def modifier_projet(projet_id: int, champs: dict) -> bool:
    """Renomme, change le montant visé ou la date, ou archive (projet fini ou abandonné)."""
    propres: dict = {}
    if "nom" in champs:
        propres["nom"] = _nom(champs["nom"], "Projet")
    if "cible_centimes" in champs:
        propres["cible_centimes"] = centimes_valides(champs["cible_centimes"], "Montant visé")
    if "date_cible" in champs:
        propres["date_cible"] = _date(champs["date_cible"])
    if "archive" in champs:
        propres["archive"] = int(bool(champs["archive"]))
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
