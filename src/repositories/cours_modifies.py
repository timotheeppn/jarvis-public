"""Requêtes sur la table `cours_modifies` (séances de l'emploi du temps déplacées ou annulées)."""

from __future__ import annotations

import sqlite3


def du_jour(conn: sqlite3.Connection, jour: str) -> list[dict]:
    """Modifications qui touchent `jour` : séances prévues ce jour-là, ou déplacées vers lui."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM cours_modifies WHERE date_origine = ? OR date = ?", (jour, jour)
        )
    ]


def enregistrer(conn: sqlite3.Connection, m: dict) -> None:
    """Crée ou remplace la modification d'une séance (uid, date_origine, debut_origine)."""
    conn.execute(
        "INSERT INTO cours_modifies (uid, date_origine, debut_origine, titre, annule, date, debut, "
        "fin, lieu, source) VALUES (:uid, :date_origine, :debut_origine, :titre, :annule, :date, "
        ":debut, :fin, :lieu, :source) ON CONFLICT (uid, date_origine, debut_origine) DO UPDATE "
        "SET annule = excluded.annule, date = excluded.date, debut = excluded.debut, "
        "fin = excluded.fin, lieu = excluded.lieu, source = excluded.source, "
        "cree_le = datetime('now', 'localtime')",
        m,
    )


def retirer(conn: sqlite3.Connection, uid: str, date_origine: str, debut_origine: str) -> None:
    conn.execute(
        "DELETE FROM cours_modifies WHERE uid = ? AND date_origine = ? AND debut_origine = ?",
        (uid, date_origine, debut_origine),
    )
