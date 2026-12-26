"""Requêtes sur `suivis` et `suivi_valeurs` (src/services/suivis.py)."""

from __future__ import annotations

import sqlite3


def liste(conn: sqlite3.Connection) -> list[dict]:
    """Suivis en cours, dans l'ordre de création."""
    return [dict(r) for r in conn.execute("SELECT * FROM suivis WHERE archive = 0 ORDER BY id")]


def lire(conn: sqlite3.Connection, suivi_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM suivis WHERE id = ?", (suivi_id,)).fetchone()
    return dict(r) if r else None


def par_cle(conn: sqlite3.Connection, cle: str) -> dict | None:
    r = conn.execute("SELECT * FROM suivis WHERE cle = ?", (cle,)).fetchone()
    return dict(r) if r else None


def creer(
    conn: sqlite3.Connection, nom: str, cle: str, genre: str, unite: str | None, jour: str
) -> bool:
    """False si un suivi de ce nom existe déjà (deux appareils en même temps, par exemple)."""
    cur = conn.execute(
        "INSERT INTO suivis (nom, cle, genre, unite, cree_le) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(cle) DO NOTHING",
        (nom, cle, genre, unite, jour),
    )
    return cur.rowcount > 0


def archiver(conn: sqlite3.Connection, suivi_id: int, archive: bool) -> None:
    conn.execute("UPDATE suivis SET archive = ? WHERE id = ?", (int(archive), suivi_id))


def ecrire(
    conn: sqlite3.Connection, suivi_id: int, date: str, valeur: float | None, texte: str | None
) -> None:
    """Écrit la valeur du jour (remplace l'ancienne) ; les deux à None : l'efface."""
    if valeur is None and texte is None:
        conn.execute("DELETE FROM suivi_valeurs WHERE suivi_id = ? AND date = ?", (suivi_id, date))
        return
    conn.execute(
        "INSERT INTO suivi_valeurs (suivi_id, date, valeur, texte) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(suivi_id, date) DO UPDATE SET valeur = excluded.valeur, texte = excluded.texte",
        (suivi_id, date, valeur, texte),
    )


def valeur(conn: sqlite3.Connection, suivi_id: int, date: str) -> tuple[float | None, str | None]:
    r = conn.execute(
        "SELECT valeur, texte FROM suivi_valeurs WHERE suivi_id = ? AND date = ?", (suivi_id, date)
    ).fetchone()
    return (r[0], r[1]) if r else (None, None)


def valeurs(conn: sqlite3.Connection, debut: str, fin: str) -> list[dict]:
    """Valeurs de `debut` à `fin` compris (suivis arrêtés aussi), avec leur suivi."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT v.suivi_id, v.date, v.valeur, v.texte, s.nom, s.genre, s.unite "
            "FROM suivi_valeurs v JOIN suivis s ON s.id = v.suivi_id "
            "WHERE v.date BETWEEN ? AND ? ORDER BY v.date, s.id",
            (debut, fin),
        )
    ]
