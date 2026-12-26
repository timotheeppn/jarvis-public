"""Requêtes sur `notifications` et `mails_traites` (boîte Gmail lue par Jarvis)."""

from __future__ import annotations

import sqlite3


def deja_traites(conn: sqlite3.Connection, cles: list[str]) -> set[str]:
    """Clés (Message-ID) déjà traitées parmi `cles`."""
    vues: set[str] = set()
    for i in range(0, len(cles), 500):  # limite de paramètres de SQLite
        lot = cles[i : i + 500]
        marques = ",".join("?" * len(lot))
        vues |= {
            r[0]
            for r in conn.execute(
                f"SELECT message_id FROM mails_traites WHERE message_id IN ({marques})", lot
            )
        }
    return vues


def marquer_traite(conn: sqlite3.Connection, cle: str) -> None:
    conn.execute("INSERT OR IGNORE INTO mails_traites (message_id) VALUES (?)", (cle,))


def ajouter(
    conn: sqlite3.Connection,
    source: str,
    titre: str,
    texte: str | None = None,
    lien: str | None = None,
    rdv_id: int | None = None,
) -> int:
    cur = conn.execute(
        "INSERT INTO notifications (source, titre, texte, lien, rdv_id) VALUES (?, ?, ?, ?, ?)",
        (source, titre, texte, lien, rdv_id),
    )
    return int(cur.lastrowid)


def derniere(conn: sqlite3.Connection, source: str) -> dict | None:
    r = conn.execute(
        "SELECT * FROM notifications WHERE source = ? ORDER BY id DESC LIMIT 1", (source,)
    ).fetchone()
    return dict(r) if r else None


def lire(conn: sqlite3.Connection, notif_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM notifications WHERE id = ?", (notif_id,)).fetchone()
    return dict(r) if r else None


def liste(conn: sqlite3.Connection, non_lues: bool, limite: int) -> list[dict]:
    filtre = "WHERE lue = 0" if non_lues else ""
    return [
        dict(r)
        for r in conn.execute(
            f"SELECT * FROM notifications {filtre} ORDER BY id DESC LIMIT ?", (limite,)
        )
    ]


def nombre_non_lues(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM notifications WHERE lue = 0").fetchone()[0]


def marquer_lue(conn: sqlite3.Connection, notif_id: int | None = None) -> int:
    """Marque une notification lue (ou toutes, sans `notif_id`). Renvoie le nombre changé."""
    if notif_id is None:
        return conn.execute("UPDATE notifications SET lue = 1 WHERE lue = 0").rowcount
    return conn.execute(
        "UPDATE notifications SET lue = 1 WHERE id = ? AND lue = 0", (notif_id,)
    ).rowcount


def marquer_source_lue(conn: sqlite3.Connection, source: str) -> None:
    conn.execute("UPDATE notifications SET lue = 1 WHERE source = ? AND lue = 0", (source,))


def rdv_annule(conn: sqlite3.Connection, notif_id: int, texte: str) -> None:
    conn.execute(
        "UPDATE notifications SET rdv_id = NULL, lue = 1, texte = ? WHERE id = ?",
        (texte, notif_id),
    )
