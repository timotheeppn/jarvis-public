"""Requêtes sur `journal_quotidien` (une ligne par jour)."""

from __future__ import annotations

import sqlite3

COLONNES = (
    "travail_redige",
    "notions",
    "sport_type",
    "sport_min",
    "sport_notes",
    "focus_min",
    "poids_kg",
    "nlh_avancement",
    "nlh_pct",
    "coucher",
    "lever",
    "sommeil_min",
    "ecran_min",
    "sans_sport",
)


def lire(conn: sqlite3.Connection, date_entry: str) -> dict | None:
    row = conn.execute(
        "SELECT * FROM journal_quotidien WHERE date_entry = ?", (date_entry,)
    ).fetchone()
    return dict(row) if row else None


def enregistrer(conn: sqlite3.Connection, date_entry: str, valeurs: dict) -> None:
    """Crée ou remplace l'entrée du jour (seules les colonnes connues sont écrites)."""
    cols = [c for c in COLONNES if c in valeurs]
    placeholders = ", ".join("?" for _ in cols)
    maj = ", ".join(f"{c} = excluded.{c}" for c in cols)
    conn.execute(
        f"INSERT INTO journal_quotidien (date_entry, {', '.join(cols)}) "
        f"VALUES (?, {placeholders}) "
        f"ON CONFLICT(date_entry) DO UPDATE SET {maj}, maj_le = datetime('now', 'localtime')",
        (date_entry, *[valeurs[c] for c in cols]),
    )


def maj_sommeil(conn: sqlite3.Connection, date_entry: str, sommeil_min: int | None) -> None:
    """Écrit la durée de sommeil calculée (sans toucher à maj_le : ce n'est pas une saisie)."""
    conn.execute(
        "UPDATE journal_quotidien SET sommeil_min = ? WHERE date_entry = ?",
        (sommeil_min, date_entry),
    )


def ecrire_colonne(conn: sqlite3.Connection, date_entry: str, colonne: str, valeur) -> None:
    """Écrit une seule colonne du jour (crée la ligne au besoin) sans toucher aux autres."""
    if colonne not in COLONNES:
        raise ValueError(f"Colonne inconnue : {colonne}")
    conn.execute(
        f"INSERT INTO journal_quotidien (date_entry, {colonne}) VALUES (?, ?) "
        f"ON CONFLICT(date_entry) DO UPDATE SET {colonne} = excluded.{colonne}, "
        "maj_le = datetime('now', 'localtime')",
        (date_entry, valeur),
    )


def ajouter_focus(conn: sqlite3.Connection, date_entry: str, minutes: int) -> int:
    """Ajoute des minutes au focus_min du jour, plafonné à 24 h, en une seule instruction : deux
    ajouts simultanés comptent tous les deux. Renvoie le nouveau total."""
    return conn.execute(
        "INSERT INTO journal_quotidien (date_entry, focus_min) VALUES (?, min(?, 1440)) "
        "ON CONFLICT(date_entry) DO UPDATE SET "
        "focus_min = min(coalesce(focus_min, 0) + excluded.focus_min, 1440), "
        "maj_le = datetime('now', 'localtime') RETURNING focus_min",
        (date_entry, minutes),
    ).fetchone()[0]


def pesees(conn: sqlite3.Connection) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT date_entry AS date, poids_kg FROM journal_quotidien "
            "WHERE poids_kg IS NOT NULL ORDER BY date_entry DESC"
        )
    ]


def supprimer(conn: sqlite3.Connection, date_entry: str) -> None:
    conn.execute("DELETE FROM journal_quotidien WHERE date_entry = ?", (date_entry,))
    conn.execute("DELETE FROM journal_seances WHERE date_entry = ?", (date_entry,))


def historique(conn: sqlite3.Connection, depuis: str | None = None) -> list[dict]:
    sql = "SELECT * FROM journal_quotidien"
    params: tuple = ()
    if depuis:
        sql += " WHERE date_entry >= ?"
        params = (depuis,)
    return [dict(r) for r in conn.execute(sql + " ORDER BY date_entry DESC", params)]


def seances(conn: sqlite3.Connection, date_entry: str) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM journal_seances WHERE date_entry = ? ORDER BY id", (date_entry,)
        )
    ]


def seances_depuis(conn: sqlite3.Connection, depuis: str | None = None) -> list[dict]:
    sql = "SELECT * FROM journal_seances"
    params: tuple = ()
    if depuis:
        sql += " WHERE date_entry >= ?"
        params = (depuis,)
    return [dict(r) for r in conn.execute(sql + " ORDER BY date_entry, id", params)]


def remplacer_seances(conn: sqlite3.Connection, date_entry: str, liste: list[dict]) -> None:
    conn.execute("DELETE FROM journal_seances WHERE date_entry = ?", (date_entry,))
    conn.executemany(
        "INSERT INTO journal_seances (date_entry, categorie, duree_min, notes) VALUES (?, ?, ?, ?)",
        [(date_entry, s["categorie"], s["duree_min"], s["notes"]) for s in liste],
    )


def ajouter_seance(conn: sqlite3.Connection, date_entry: str, seance: dict) -> int:
    cur = conn.execute(
        "INSERT INTO journal_seances (date_entry, categorie, duree_min, notes) VALUES (?, ?, ?, ?)",
        (date_entry, seance["categorie"], seance["duree_min"], seance["notes"]),
    )
    # une séance ce jour-là : ce n'est plus un jour « sans sport »
    conn.execute("UPDATE journal_quotidien SET sans_sport = 0 WHERE date_entry = ?", (date_entry,))
    return cur.lastrowid


def supprimer_seance(conn: sqlite3.Connection, seance_id: int) -> bool:
    return conn.execute("DELETE FROM journal_seances WHERE id = ?", (seance_id,)).rowcount > 0
