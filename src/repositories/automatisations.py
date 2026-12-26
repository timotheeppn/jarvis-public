"""Requêtes sur `routines`, `methodes` et `demandes` (page Automatisations)."""

from __future__ import annotations

import sqlite3

TABLES = ("routines", "methodes", "demandes")


def liste(conn: sqlite3.Connection, table: str) -> list[dict]:
    assert table in TABLES
    return [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id")]


def lire(conn: sqlite3.Connection, table: str, ligne_id: int) -> dict | None:
    assert table in TABLES
    r = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (ligne_id,)).fetchone()
    return dict(r) if r else None


def par_cle(conn: sqlite3.Connection, table: str, cle: str) -> dict | None:
    assert table in TABLES
    r = conn.execute(f"SELECT * FROM {table} WHERE cle = ?", (cle,)).fetchone()
    return dict(r) if r else None


def creer(conn: sqlite3.Connection, table: str, champs: dict) -> int | None:
    """Id de la ligne créée, ou None si une ligne du même nom (`cle`) existe déjà.
    Noms de colonnes fixés par le service, jamais une saisie."""
    assert table in TABLES
    cur = conn.execute(
        f"INSERT INTO {table} ({', '.join(champs)}) VALUES ({', '.join('?' * len(champs))}) "
        "ON CONFLICT(cle) DO NOTHING",
        tuple(champs.values()),
    )
    return int(cur.lastrowid) if cur.rowcount > 0 else None


def modifier(conn: sqlite3.Connection, table: str, ligne_id: int, champs: dict) -> None:
    assert table in TABLES
    for colonne, valeur in champs.items():
        conn.execute(f"UPDATE {table} SET {colonne} = ? WHERE id = ?", (valeur, ligne_id))


def supprimer(conn: sqlite3.Connection, table: str, ligne_id: int) -> bool:
    assert table in TABLES
    return conn.execute(f"DELETE FROM {table} WHERE id = ?", (ligne_id,)).rowcount > 0


def prendre(conn: sqlite3.Connection, routine_id: int, jour: str) -> bool:
    """Réserve le passage du jour : vrai une seule fois par jour, même après une relance."""
    return (
        conn.execute(
            "UPDATE routines SET derniere_le = ? WHERE id = ? AND active = 1 "
            "AND derniere_le IS NOT ?",
            (jour, routine_id, jour),
        ).rowcount
        > 0
    )
