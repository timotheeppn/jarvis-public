"""Requêtes sur les données de l'app Santé (`sante_jours`, `sante_journal`)."""

from __future__ import annotations

import sqlite3

_TRACE = (
    "genre, debut, fin, date_entry, categorie, duree_min, notes, poids_kg, jour_cree"  # colonnes
)


def jours(conn: sqlite3.Connection) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT date, mesure, valeur, unite, source, export_le FROM sante_jours ORDER BY date"
        )
    ]


def ecrire_jours(conn: sqlite3.Connection, lignes: list[dict]) -> None:
    conn.executemany(
        "INSERT INTO sante_jours (date, mesure, valeur, unite, source, export_le) "
        "VALUES (:date, :mesure, :valeur, :unite, :source, :export_le) "
        "ON CONFLICT(date, mesure) DO UPDATE SET valeur = excluded.valeur, "
        "unite = excluded.unite, source = excluded.source, export_le = excluded.export_le",
        lignes,
    )


def traces(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute(f"SELECT {_TRACE} FROM sante_journal ORDER BY debut")]


def ajouter_trace(conn: sqlite3.Connection, trace: dict) -> None:
    vide = dict.fromkeys(("categorie", "duree_min", "notes", "poids_kg"))
    conn.execute(
        f"INSERT INTO sante_journal ({_TRACE}) VALUES (:genre, :debut, :fin, :date_entry, "
        ":categorie, :duree_min, :notes, :poids_kg, :jour_cree)",
        {**vide, **trace},
    )


def creer_jour(conn: sqlite3.Connection, date_entry: str) -> bool:
    """Crée le jour dans le journal s'il n'existe pas. Vrai s'il vient d'être créé."""
    cur = conn.execute(
        "INSERT INTO journal_quotidien (date_entry) VALUES (?) ON CONFLICT DO NOTHING",
        (date_entry,),
    )
    return cur.rowcount > 0


def ecrire_poids(conn: sqlite3.Connection, date_entry: str, poids_kg: float | None) -> None:
    """Sans toucher à maj_le : ce n'est pas une saisie."""
    conn.execute(
        "UPDATE journal_quotidien SET poids_kg = ? WHERE date_entry = ?", (poids_kg, date_entry)
    )


def vider(conn: sqlite3.Connection) -> int:
    """Efface toutes les données importées ; renvoie le nombre de valeurs quotidiennes effacées."""
    conn.execute("DELETE FROM sante_journal")
    return conn.execute("DELETE FROM sante_jours").rowcount
