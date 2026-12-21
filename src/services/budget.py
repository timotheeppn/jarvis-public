"""Budget mensuel de Jarvis, en centimes entiers : plafonds par catégorie, dépenses, épargne.

Dépenses saisies à la main, ou débits bancaires classés (src/services/banque.py). Aucun calcul en
nombres à virgule.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re

from src.database.connection import db_session

MAX_CENTIMES = 100_000_000  # 1 million d'euros : garde-fou contre une faute de frappe
_MOIS = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def epargne_placee_centimes() -> int:
    """Somme du dernier solde connu de chaque compte actif (tables `comptes`, `soldes_comptes`)."""
    with db_session() as conn:
        total = conn.execute(
            """SELECT coalesce(sum(sc.solde), 0) FROM soldes_comptes sc JOIN comptes c ON c.id = sc.compte_id
               WHERE c.actif = 1 AND sc.date_snapshot = (
                   SELECT max(date_snapshot) FROM soldes_comptes s2 WHERE s2.compte_id = sc.compte_id)"""
        ).fetchone()[0]
    return round(total * 100)


class BudgetInvalide(ValueError):
    """Saisie de budget refusée (montant, date, mois, catégorie) : 422 côté API."""

    pass


def _montant(centimes: int, nom: str, zero_permis: bool = False) -> int:
    """Montant en centimes entiers, dans les bornes.

    Refuse explicitement un bool (`True` est un int en Python) et tout ce qui n'est pas un
    int : l'argent ne passe jamais par un float. `MAX_CENTIMES` protège d'une faute de frappe.
    """
    if not isinstance(centimes, int) or isinstance(centimes, bool):
        raise BudgetInvalide(f"{nom} : un nombre entier de centimes est attendu.")
    if centimes < 0 or (centimes == 0 and not zero_permis) or centimes > MAX_CENTIMES:
        raise BudgetInvalide(f"{nom} : montant hors limites.")
    return centimes


def mois_valide(mois: str) -> str:
    """Mois `AAAA-MM` (mois 01 à 12), sinon `BudgetInvalide`."""
    if not _MOIS.match(mois or ""):
        raise BudgetInvalide(f"Mois invalide : {mois!r} (format AAAA-MM).")
    return mois


def tableau(mois: str, aujourd_hui: dt.date) -> dict:
    """Tableau d'un mois : catégories actives avec dépensé et reste, dépenses du mois,
    revenus, objectif et épargne (revenus − dépenses), jours restants dans le mois.

    Le reste peut être négatif (dépassement) : l'interface l'affiche en rouge plutôt que de
    le cacher. L'épargne placée vient des soldes des comptes existants (montants REAL de
    l'ancienne interface) et n'est qu'arrondie au centime pour l'affichage.
    """
    mois = mois_valide(mois)
    with db_session() as conn:
        cats = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM budget_categories WHERE actif = 1 ORDER BY ordre, id"
            )
        ]
        depenses = [
            dict(r)
            for r in conn.execute(
                "SELECT d.*, c.nom AS categorie FROM budget_depenses d "
                "JOIN budget_categories c ON c.id = d.categorie_id "
                "WHERE substr(d.date_depense, 1, 7) = ? ORDER BY d.date_depense DESC, d.id DESC",
                (mois,),
            )
        ]
        ligne = conn.execute("SELECT * FROM budget_mois WHERE mois = ?", (mois,)).fetchone()
    par_cat: dict[int, int] = {}
    for d in depenses:
        par_cat[d["categorie_id"]] = par_cat.get(d["categorie_id"], 0) + d["montant_centimes"]
    for c in cats:
        c["depense_centimes"] = par_cat.get(c["id"], 0)
        c["reste_centimes"] = c["plafond_centimes"] - c["depense_centimes"]
    total_depense = sum(par_cat.values())
    revenus = ligne["revenus_centimes"] if ligne else 0
    annee, m = int(mois[:4]), int(mois[5:])
    dernier = dt.date(annee, m, calendar.monthrange(annee, m)[1])
    if dt.date(annee, m, 1) <= aujourd_hui <= dernier:
        jours_restants = (dernier - aujourd_hui).days + 1
    else:
        jours_restants = 0 if aujourd_hui > dernier else calendar.monthrange(annee, m)[1]
    return {
        "mois": mois,
        "jours_restants": jours_restants,
        "categories": cats,
        "depenses": depenses,
        "revenus_centimes": revenus,
        "objectif_epargne_centimes": ligne["objectif_epargne_centimes"] if ligne else 0,
        "plafond_total_centimes": sum(c["plafond_centimes"] for c in cats),
        "depense_totale_centimes": total_depense,
        "epargne_centimes": revenus - total_depense,
        "epargne_placee_centimes": epargne_placee_centimes(),
    }


def ajouter_depense(
    date_depense: str, montant_centimes: int, categorie_id: int, libelle: str | None
) -> int:
    """Enregistre une dépense (montant > 0) dans une catégorie active."""
    try:
        jour = dt.date.fromisoformat(date_depense).isoformat()
    except (TypeError, ValueError) as exc:
        raise BudgetInvalide(f"Date invalide : {date_depense!r} (format AAAA-MM-JJ).") from exc
    with db_session() as conn:
        return inserer_depense(conn, jour, montant_centimes, categorie_id, libelle)


def inserer_depense(
    conn, jour: str, montant_centimes: int, categorie_id: int, libelle: str | None
) -> int:
    """Insère une dépense dans la transaction en cours (saisie, ou débit bancaire classé)."""
    montant = _montant(montant_centimes, "Montant")
    if not conn.execute(
        "SELECT 1 FROM budget_categories WHERE id = ? AND actif = 1", (categorie_id,)
    ).fetchone():
        raise BudgetInvalide("Catégorie inconnue.")
    cur = conn.execute(
        "INSERT INTO budget_depenses (date_depense, montant_centimes, categorie_id, libelle) "
        "VALUES (?, ?, ?, ?)",
        (jour, montant, categorie_id, (libelle or "").strip() or None),
    )
    return int(cur.lastrowid)


def supprimer_depense(depense_id: int) -> bool:
    """Supprime une dépense ; False si elle n'existait pas."""
    with db_session() as conn:
        return conn.execute("DELETE FROM budget_depenses WHERE id = ?", (depense_id,)).rowcount > 0


def ajouter_categorie(nom: str, plafond_centimes: int) -> int:
    """Crée une catégorie, ou réactive une catégorie masquée du même nom.

    Réactiver plutôt que recréer : les dépenses passées restent rattachées à la même ligne.
    """
    nom = (nom or "").strip()
    if not nom or len(nom) > 60:
        raise BudgetInvalide("Nom de catégorie : obligatoire, 60 caractères au plus.")
    plafond = _montant(plafond_centimes, "Plafond", zero_permis=True)
    with db_session() as conn:
        existante = conn.execute(
            "SELECT id, actif FROM budget_categories WHERE nom = ?", (nom,)
        ).fetchone()
        if existante and existante["actif"]:
            raise BudgetInvalide(f"La catégorie « {nom} » existe déjà.")
        if existante:  # catégorie masquée : on la réactive
            conn.execute(
                "UPDATE budget_categories SET actif = 1, plafond_centimes = ? WHERE id = ?",
                (plafond, existante["id"]),
            )
            return int(existante["id"])
        ordre = conn.execute(
            "SELECT COALESCE(MAX(ordre), 0) + 1 FROM budget_categories"
        ).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO budget_categories (nom, plafond_centimes, ordre) VALUES (?, ?, ?)",
            (nom, plafond, ordre),
        )
        return int(cur.lastrowid)


def modifier_categorie(categorie_id: int, plafond_centimes: int | None, actif: bool | None) -> bool:
    """Change le plafond mensuel et/ou masque une catégorie (jamais supprimée : historique)."""
    with db_session() as conn:
        if not conn.execute(
            "SELECT 1 FROM budget_categories WHERE id = ?", (categorie_id,)
        ).fetchone():
            return False
        if plafond_centimes is not None:
            conn.execute(
                "UPDATE budget_categories SET plafond_centimes = ? WHERE id = ?",
                (_montant(plafond_centimes, "Plafond", zero_permis=True), categorie_id),
            )
        if actif is not None:
            conn.execute(
                "UPDATE budget_categories SET actif = ? WHERE id = ?", (int(actif), categorie_id)
            )
        return True


def regler_mois(mois: str, revenus_centimes: int, objectif_epargne_centimes: int) -> None:
    """Enregistre revenus et objectif d'épargne d'un mois (insertion ou mise à jour)."""
    mois = mois_valide(mois)
    revenus = _montant(revenus_centimes, "Revenus", zero_permis=True)
    objectif = _montant(objectif_epargne_centimes, "Objectif d'épargne", zero_permis=True)
    with db_session() as conn:
        conn.execute(
            "INSERT INTO budget_mois (mois, revenus_centimes, objectif_epargne_centimes) VALUES (?, ?, ?) "
            "ON CONFLICT(mois) DO UPDATE SET revenus_centimes = excluded.revenus_centimes, "
            "objectif_epargne_centimes = excluded.objectif_epargne_centimes",
            (mois, revenus, objectif),
        )
