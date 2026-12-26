"""Requêtes sur `epargne_livrets`, `epargne_projets`, `epargne_mouvements` et `epargne_reglages` (src/services/epargne.py)."""

from __future__ import annotations

import sqlite3


def livrets(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM epargne_livrets ORDER BY nom")]


def regler_livret(conn: sqlite3.Connection, nom: str, centimes: int, jour: str) -> None:
    conn.execute(
        "INSERT INTO epargne_livrets (nom, solde_centimes, maj_le) VALUES (?, ?, ?) "
        "ON CONFLICT(nom) DO UPDATE SET solde_centimes = excluded.solde_centimes, maj_le = excluded.maj_le",
        (nom, centimes, jour),
    )


def supprimer_livret(conn: sqlite3.Connection, livret_id: int) -> bool:
    return conn.execute("DELETE FROM epargne_livrets WHERE id = ?", (livret_id,)).rowcount > 0


def projets(conn: sqlite3.Connection) -> list[dict]:
    """Projets en cours, avec la somme mise de côté, les plus proches de leur date d'abord."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT p.*, coalesce(sum(m.montant_centimes), 0) AS mis_de_cote_centimes "
            "FROM epargne_projets p LEFT JOIN epargne_mouvements m ON m.projet_id = p.id "
            "WHERE p.archive = 0 GROUP BY p.id "
            "ORDER BY p.date_cible IS NULL, p.date_cible, p.id"
        )
    ]


def projet(conn: sqlite3.Connection, projet_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM epargne_projets WHERE id = ?", (projet_id,)).fetchone()


def creer_projet(
    conn: sqlite3.Connection,
    nom: str,
    cible: int,
    date_cible: str | None,
    jour: str,
    description: str | None = None,
) -> int:
    cur = conn.execute(
        "INSERT INTO epargne_projets (nom, cible_centimes, date_cible, cree_le, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (nom, cible, date_cible, jour, description),
    )
    return int(cur.lastrowid)


def modifier_projet(conn: sqlite3.Connection, projet_id: int, champs: dict) -> None:
    # Noms de colonnes fixés par le service (jamais une saisie) : pas d'injection possible.
    for colonne, valeur in champs.items():
        conn.execute(f"UPDATE epargne_projets SET {colonne} = ? WHERE id = ?", (valeur, projet_id))


def supprimer_projet(conn: sqlite3.Connection, projet_id: int) -> bool:
    return conn.execute("DELETE FROM epargne_projets WHERE id = ?", (projet_id,)).rowcount > 0


def ajouter_mouvement(
    conn: sqlite3.Connection, projet_id: int, jour: str, centimes: int, note: str | None
) -> None:
    conn.execute(
        "INSERT INTO epargne_mouvements (projet_id, jour, montant_centimes, note) VALUES (?, ?, ?, ?)",
        (projet_id, jour, centimes, note),
    )


def mouvements(conn: sqlite3.Connection, projet_id: int, limite: int = 5) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, jour, montant_centimes, note FROM epargne_mouvements WHERE projet_id = ? "
            "ORDER BY jour DESC, id DESC LIMIT ?",
            (projet_id, limite),
        )
    ]


SEUIL_DEFAUT = 100_000  # 1 000 €, même valeur que le DEFAULT de la colonne


def reglages(conn: sqlite3.Connection) -> tuple[int | None, int]:
    """Épargne possible par mois (None : pas de limite) et seuil des livrets."""
    r = conn.execute(
        "SELECT max_mensuel_centimes, seuil_centimes FROM epargne_reglages WHERE id = 1"
    ).fetchone()
    return (r[0], r[1]) if r else (None, SEUIL_DEFAUT)


def regler_seuil(conn: sqlite3.Connection, centimes: int) -> None:
    conn.execute(
        "INSERT INTO epargne_reglages (id, seuil_centimes) VALUES (1, ?) "
        "ON CONFLICT(id) DO UPDATE SET seuil_centimes = excluded.seuil_centimes",
        (centimes,),
    )


def regler_epargne_max(conn: sqlite3.Connection, centimes: int | None) -> None:
    conn.execute(
        "INSERT INTO epargne_reglages (id, max_mensuel_centimes) VALUES (1, ?) "
        "ON CONFLICT(id) DO UPDATE SET max_mensuel_centimes = excluded.max_mensuel_centimes",
        (centimes,),
    )
