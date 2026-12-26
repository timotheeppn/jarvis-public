"""Ce que Jarvis apprend de Tim : méthodes à suivre, et demandes d'évolution pour Claude Code.

- **Méthode** : une façon de faire (« quand je parle de révision, prévois 45 min »). Jarvis la
  propose quand Tim le corrige ou répète une demande ; elle n'est suivie qu'une fois acceptée. Une
  méthode refusée est gardée pour ne pas être reproposée. Ce n'est que du texte donné à Claude :
  elle n'ouvre aucun droit de plus.
- **Demande d'évolution** : ce que Jarvis ne sait pas faire, ou un bug, avec un texte prêt à coller
  dans Claude Code. Jarvis ne modifie jamais son propre code.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3

from src.cerveau.analyse import sans_accents
from src.repositories import automatisations as depot

TITRE_MAX, TEXTE_MAX, BESOIN_MAX = 80, 600, 3000
METHODES_MAX = 40  # toutes partent à chaque question : au-delà, Claude s'y perd
GENRES = {"evolution": "évolution", "correctif": "correctif"}


class ApprentissageInvalide(ValueError):
    """Saisie refusée ; le message est montré tel quel."""


class Introuvable(ApprentissageInvalide):
    pass


def _propre(texte: object, maxi: int) -> str:
    return re.sub(r"[ \t]+", " ", str(texte or "")).strip()[:maxi]


def _trouver(conn: sqlite3.Connection, table: str, ligne_id: int) -> dict:
    ligne = depot.lire(conn, table, ligne_id)
    if ligne is None:
        raise Introuvable("Méthode introuvable." if table == "methodes" else "Demande introuvable.")
    return ligne


# ── Méthodes ───────────────────────────────────────────────────────────────────


def proposer(conn: sqlite3.Connection, brut: object, jour: dt.date) -> dict | None:
    """Méthode proposée par Claude ({titre, quand, faire}) → ligne à valider ; None si elle est
    incomplète ou déjà connue (même refusée)."""
    if not isinstance(brut, dict):
        return None
    titre = _propre(brut.get("titre"), TITRE_MAX)
    quand, faire = (_propre(brut.get(c), TEXTE_MAX) for c in ("quand", "faire"))
    if not (titre and quand and faire):
        return None
    champs = {"titre": titre, "cle": sans_accents(titre), "quand": quand, "faire": faire}
    nouvel_id = depot.creer(conn, "methodes", {**champs, "cree_le": jour.isoformat()})
    return depot.lire(conn, "methodes", nouvel_id) if nouvel_id else None


def accepter(conn: sqlite3.Connection, methode_id: int) -> dict:
    m = _trouver(conn, "methodes", methode_id)
    if m["statut"] != "active":
        actives = [x for x in depot.liste(conn, "methodes") if x["statut"] == "active"]
        if len(actives) >= METHODES_MAX:
            raise ApprentissageInvalide(
                f"{METHODES_MAX} méthodes au plus : oublies-en une d'abord."
            )
        depot.modifier(conn, "methodes", methode_id, {"statut": "active"})
    return m


def refuser(conn: sqlite3.Connection, methode_id: int) -> dict:
    m = _trouver(conn, "methodes", methode_id)
    depot.modifier(conn, "methodes", methode_id, {"statut": "refusee"})
    return m


def corriger(conn: sqlite3.Connection, methode_id: int, quand: str, faire: str) -> None:
    _trouver(conn, "methodes", methode_id)
    quand, faire = _propre(quand, TEXTE_MAX), _propre(faire, TEXTE_MAX)
    if not (quand and faire):
        raise ApprentissageInvalide("Remplis les deux champs.")
    depot.modifier(conn, "methodes", methode_id, {"quand": quand, "faire": faire})


def methodes_actives(conn: sqlite3.Connection) -> str:
    """Bloc donné à Claude avec chaque question ; "" sans méthode."""
    lignes = [
        f"- #{m['id']} {m['titre']}. Quand : {m['quand']} Faire : {m['faire']}"
        for m in depot.liste(conn, "methodes")
        if m["statut"] == "active"
    ]
    return "\n".join(["<methodes>", *lignes, "</methodes>"]) if lignes else ""


def methodes_a_valider(conn: sqlite3.Connection) -> list[str]:
    lignes = [
        f"- #{m['id']} {m['titre']} : quand {m['quand']} ; {m['faire']}"
        for m in depot.liste(conn, "methodes")
        if m["statut"] == "proposee"
    ]
    return ["Méthodes proposées, en attente de son accord (#id) :", *lignes] if lignes else []


# ── Demandes d'évolution ───────────────────────────────────────────────────────


def demander(
    conn: sqlite3.Connection, titre: str, genre: str, besoin: str, jour: dt.date
) -> dict | None:
    """Note une demande ; None si une demande ouverte du même titre existe. Une demande déjà
    faite qui revient est rouverte avec sa nouvelle description."""
    titre, besoin = _propre(titre, TITRE_MAX), _propre(besoin, BESOIN_MAX)
    if not (titre and besoin):
        raise ApprentissageInvalide("Demande incomplète : un titre et une description.")
    champs = {
        "titre": titre,
        "cle": sans_accents(titre),
        "genre": genre if genre in GENRES else "evolution",
        "besoin": besoin,
        "cree_le": jour.isoformat(),
    }
    existante = depot.par_cle(conn, "demandes", champs["cle"])
    if existante and not existante["faite"]:
        return None
    if existante:
        depot.modifier(conn, "demandes", existante["id"], {**champs, "faite": 0})
        return depot.lire(conn, "demandes", existante["id"])
    nouvel_id = depot.creer(conn, "demandes", champs)
    return depot.lire(conn, "demandes", nouvel_id) if nouvel_id else None


def cloturer(conn: sqlite3.Connection, demande_id: int, faite: bool) -> None:
    _trouver(conn, "demandes", demande_id)
    depot.modifier(conn, "demandes", demande_id, {"faite": int(faite)})


def oublier(conn: sqlite3.Connection, table: str, ligne_id: int) -> dict:
    """Supprime une méthode ou une demande."""
    ligne = _trouver(conn, table, ligne_id)
    depot.supprimer(conn, table, ligne_id)
    return ligne


def texte_pour_claude_code(d: dict) -> str:
    """Demande complète, à coller telle quelle dans Claude Code ouvert sur le dépôt."""
    if d["genre"] == "correctif":
        quoi = "Corrige ce problème dans Jarvis"
        fin = "Reproduis d'abord le problème par un test qui échoue, puis corrige la cause."
    else:
        quoi = "Ajoute ceci à Jarvis"
        fin = "Cherche d'abord dans le code si une partie existe déjà, et dis-le-moi : pas de doublon."
    return (
        f"{quoi} : {d['titre']}\n\n"
        f"Besoin (noté par Jarvis le {d['cree_le']}) :\n{d['besoin']}\n\n"
        f"{fin}\n"
        "Suis CLAUDE.md : la solution la plus simple, des tests, CHANGELOG et docs à jour, une "
        "branche et une PR vers main. S'il manque une information, pose-moi la question avant de coder."
    )


def etat(conn: sqlite3.Connection) -> dict:
    """Méthodes (sauf refusées) et demandes, pour la page Automatisations."""
    return {
        "methodes": [
            {c: m[c] for c in ("id", "titre", "quand", "faire", "statut")}
            for m in depot.liste(conn, "methodes")
            if m["statut"] != "refusee"
        ],
        "demandes": [
            {
                **{c: d[c] for c in ("id", "titre", "genre", "besoin", "cree_le")},
                "faite": bool(d["faite"]),
                "texte": texte_pour_claude_code(d),
            }
            for d in reversed(depot.liste(conn, "demandes"))
        ],
    }
