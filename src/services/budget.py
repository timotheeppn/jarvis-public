"""Budget mensuel de Jarvis, en centimes entiers : revenus, dépenses, frais fixes prévus.

Revenus et dépenses du mois viennent des comptes reliés (src/services/banque.py : crédits et
débits, sauf opérations écartées et virements entre ses propres comptes, repérés par
`virements_internes`). Les revenus prévus se détaillent par source (salaire,
activités, aides…) et chaque frais fixe en lignes (Logement → loyer, électricité) : revenus
prévus moins frais fixes, c'est ce que les projets peuvent recevoir (src/services/epargne.py). Le détail des
achats triés reste dans l'appli Bankin' (choix du 22/12/2026). Aucun calcul en nombres à virgule.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
import unicodedata

from src.database.connection import db_session
from src.repositories import banque as banque_depot

MAX_CENTIMES = 100_000_000  # 1 million d'euros : garde-fou contre une faute de frappe
_MOIS = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class BudgetInvalide(ValueError):
    """Saisie de budget refusée (montant, date, mois, catégorie) : 422 côté API."""

    pass


def centimes_valides(centimes: int, nom: str, zero_permis: bool = False) -> int:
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


def _mois_precedent(mois: str, n: int = 1) -> str:
    annee, m = int(mois[:4]), int(mois[5:]) - n
    while m < 1:
        annee, m = annee - 1, m + 12
    return f"{annee:04d}-{m:02d}"


MARGE_VIREMENT_JOURS = 4  # un virement met au plus quelques jours à arriver sur l'autre compte
_CIVILITES = {"m", "mr", "mme", "mlle", "monsieur", "madame"}
# Contrepartie d'un libellé : « POUR: X 15 12… », « DE: X MOTIF: … », « Payment from X »
_CONTREPARTIE = re.compile(
    r"\b(?:pour|de)\s*:\s*(.+?)(?=\s+(?:motif|ref|date|id)\b|\s+\d|$)|\bfrom\s+(.+)$", re.I
)


def _contrepartie(libelle: str) -> str:
    """Qui envoie ou reçoit l'argent, sans le motif : le nom du titulaire dans le motif d'un
    prélèvement (« EDF … MOTIF: NOM PRÉNOM ») ne fait pas un virement vers soi."""
    m = _CONTREPARTIE.search(libelle)
    return (m.group(1) or m.group(2)) if m else ""


def _mots(texte: str) -> set[str]:
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return set(re.findall(r"[a-z]{2,}", texte)) - _CIVILITES


def virements_internes(operations: list[dict], titulaires: list[str]) -> set[int]:
    """Identifiants des opérations qui sont des virements entre ses propres comptes : ni revenu
    ni dépense. Deux cas :
    - un débit et un crédit du même montant sur deux comptes reliés différents, à moins de
      `MARGE_VIREMENT_JOURS` jours d'écart (compte courant → néobanque) ;
    - une contrepartie (« POUR: … », « DE: … », « from … ») qui contient tout le nom d'un
      titulaire (prénom et nom, au moins deux mots) : virement vers soi, par exemple vers un
      livret que la banque ne partage pas. Un virement de la famille, qui ne porte que le nom de
      famille, reste un revenu ; un nom cité dans le motif ne compte pas."""
    noms = [m for m in (_mots(x) for x in titulaires) if len(m) >= 2]
    internes = {
        o["id"] for o in operations if any(n <= _mots(_contrepartie(o["libelle"])) for n in noms)
    }
    credits = [o for o in operations if o["montant_centimes"] > 0]
    pris: set[int] = set()
    for d in (o for o in operations if o["montant_centimes"] < 0):
        jour = dt.date.fromisoformat(d["date_operation"][:10])
        for c in credits:
            if (
                c["id"] not in pris
                and c["compte_id"] != d["compte_id"]
                and c["montant_centimes"] == -d["montant_centimes"]
                and abs((dt.date.fromisoformat(c["date_operation"][:10]) - jour).days)
                <= MARGE_VIREMENT_JOURS
            ):
                internes |= {d["id"], c["id"]}
                pris.add(c["id"])
                break
    return internes


def _banque_mois(conn, mois: str) -> dict:
    """Crédits et débits du mois lus à la banque, sans les opérations écartées ni les virements
    entre ses comptes (qui seraient comptés deux fois : sortie d'un compte, entrée sur l'autre)."""
    annee, m = int(mois[:4]), int(mois[5:])
    marge = dt.timedelta(days=MARGE_VIREMENT_JOURS)
    debut = dt.date(annee, m, 1)
    fin = dt.date(annee, m, calendar.monthrange(annee, m)[1])
    ops = banque_depot.operations_entre(
        conn, (debut - marge).isoformat(), (fin + marge).isoformat()
    )
    titulaires = [c["nom"] for c in banque_depot.comptes(conn)]
    internes = virements_internes(ops, titulaires)
    du_mois = [o for o in ops if o["date_operation"][:7] == mois]
    for o in du_mois:
        o["interne"] = o["id"] in internes
    comptees = [o for o in du_mois if not o["ignoree"] and not o["interne"]]
    return {
        "credits": sum(o["montant_centimes"] for o in comptees if o["montant_centimes"] > 0),
        "debits": -sum(o["montant_centimes"] for o in comptees if o["montant_centimes"] < 0),
        "internes": -sum(
            o["montant_centimes"] for o in du_mois if o["interne"] and o["montant_centimes"] < 0
        ),
        "operations": sorted(du_mois, key=lambda o: (-abs(o["montant_centimes"]), -o["id"])),
    }


def _lignes(conn) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, categorie_id, nom, montant_centimes FROM budget_lignes ORDER BY ordre, id"
        )
    ]


def tableau(mois: str, aujourd_hui: dt.date) -> dict:
    """Tableau d'un mois : revenus et dépenses lus à la banque (sauf opérations écartées et
    virements entre ses comptes, dont le total est rendu à part), revenus
    prévus (lignes : salaire, activités, aides…), frais fixes par catégorie (somme de leurs lignes,
    ou montant unique sans ligne), reste du mois, toutes ses opérations (les plus grosses
    d'abord ; la page les filtre), jours restants."""
    mois = mois_valide(mois)
    with db_session() as conn:
        cats = [
            dict(r)
            for r in conn.execute(
                "SELECT id, nom, plafond_centimes FROM budget_categories WHERE actif = 1 "
                "ORDER BY ordre, id"
            )
        ]
        lignes = _lignes(conn)
        b = _banque_mois(conn, mois)
    revenus_lignes = [x for x in lignes if x["categorie_id"] is None]
    for c in cats:
        c["lignes"] = [x for x in lignes if x["categorie_id"] == c["id"]]
        c["total_centimes"] = (
            sum(x["montant_centimes"] for x in c["lignes"])
            if c["lignes"]
            else c["plafond_centimes"]
        )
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
        "revenus_lignes": revenus_lignes,
        "revenus_prevus_centimes": sum(x["montant_centimes"] for x in revenus_lignes),
        "frais_fixes_centimes": sum(c["total_centimes"] for c in cats),
        "revenus_centimes": b["credits"],
        "depense_totale_centimes": b["debits"],
        "epargne_centimes": b["credits"] - b["debits"],
        "virements_internes_centimes": b["internes"],
        "operations_banque": [
            {
                k: o[k]
                for k in (
                    "id",
                    "date_operation",
                    "montant_centimes",
                    "libelle",
                    "ignoree",
                    "interne",
                )
            }
            for o in b["operations"]
        ],
    }


def revenus_mensuels(aujourd_hui: dt.date) -> tuple[int, str]:
    """Revenus d'un mois type, pour la projection des projets : la somme des revenus détaillés
    (salaire, activités, aides…), sinon la moyenne des crédits des 3 derniers mois complets lus à
    la banque (le salaire du mois peut ne pas être encore arrivé), sinon ceux du mois en cours."""
    mois = aujourd_hui.isoformat()[:7]
    with db_session() as conn:
        prevus = conn.execute(
            "SELECT coalesce(sum(montant_centimes), 0) FROM budget_lignes WHERE categorie_id IS NULL"
        ).fetchone()[0]
        if prevus:
            return int(prevus), "détaillés"
        passes = [_banque_mois(conn, _mois_precedent(mois, n))["credits"] for n in (1, 2, 3)]
        connus = [c for c in passes if c > 0]
        if connus:
            return sum(connus) // len(connus), f"moyenne banque sur {len(connus)} mois"
        return _banque_mois(conn, mois)["credits"], "banque, mois en cours"


def ajouter_ligne(categorie_id: int | None, nom: str, montant_centimes: int) -> int:
    """Ligne de revenu (`categorie_id` None) ou détail d'un frais fixe."""
    nom = _nom_ligne(nom)
    montant = centimes_valides(montant_centimes, "Montant", zero_permis=True)
    with db_session() as conn:
        if (
            categorie_id is not None
            and not conn.execute(
                "SELECT 1 FROM budget_categories WHERE id = ? AND actif = 1", (categorie_id,)
            ).fetchone()
        ):
            raise BudgetInvalide("Catégorie inconnue.")
        ordre = conn.execute("SELECT coalesce(max(ordre), 0) + 1 FROM budget_lignes").fetchone()[0]
        cur = conn.execute(
            "INSERT INTO budget_lignes (categorie_id, nom, montant_centimes, ordre) VALUES (?, ?, ?, ?)",
            (categorie_id, nom, montant, ordre),
        )
        return int(cur.lastrowid)


def modifier_ligne(ligne_id: int, nom: str | None, montant_centimes: int | None) -> bool:
    """Renomme une ligne ou change son montant ; False si elle n'existe pas."""
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM budget_lignes WHERE id = ?", (ligne_id,)).fetchone():
            return False
        if nom is not None:
            conn.execute(
                "UPDATE budget_lignes SET nom = ? WHERE id = ?", (_nom_ligne(nom), ligne_id)
            )
        if montant_centimes is not None:
            conn.execute(
                "UPDATE budget_lignes SET montant_centimes = ? WHERE id = ?",
                (centimes_valides(montant_centimes, "Montant", zero_permis=True), ligne_id),
            )
        return True


def supprimer_ligne(ligne_id: int) -> bool:
    with db_session() as conn:
        return conn.execute("DELETE FROM budget_lignes WHERE id = ?", (ligne_id,)).rowcount > 0


def _nom_ligne(nom: str) -> str:
    nom = (nom or "").strip()
    if not nom or len(nom) > 60:
        raise BudgetInvalide("Nom de ligne : obligatoire, 60 caractères au plus.")
    return nom


def ajouter_categorie(nom: str, plafond_centimes: int) -> int:
    """Crée une catégorie, ou réactive une catégorie masquée du même nom.

    Réactiver plutôt que recréer : les dépenses passées restent rattachées à la même ligne.
    """
    nom = (nom or "").strip()
    if not nom or len(nom) > 60:
        raise BudgetInvalide("Nom de catégorie : obligatoire, 60 caractères au plus.")
    plafond = centimes_valides(plafond_centimes, "Plafond", zero_permis=True)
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
                (centimes_valides(plafond_centimes, "Plafond", zero_permis=True), categorie_id),
            )
        if actif is not None:
            conn.execute(
                "UPDATE budget_categories SET actif = ? WHERE id = ?", (int(actif), categorie_id)
            )
        return True
