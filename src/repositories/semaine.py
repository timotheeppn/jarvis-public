"""Requêtes de la méthode de la semaine : semaines (mode, priorités, revue) et sessions Pilotest."""

from __future__ import annotations

import sqlite3

CHAMPS_SEMAINE = (
    "mode",
    "priorite_1",
    "priorite_2",
    "priorite_3",
    "fait_1",
    "fait_2",
    "fait_3",
    "revue_le",
)


def semaine(conn: sqlite3.Connection, lundi: str) -> dict | None:
    r = conn.execute("SELECT * FROM semaines WHERE semaine = ?", (lundi,)).fetchone()
    return dict(r) if r else None


def derniere_avant(conn: sqlite3.Connection, lundi: str) -> dict | None:
    """Semaine enregistrée la plus récente avant `lundi` (pour reprendre son mode)."""
    r = conn.execute(
        "SELECT * FROM semaines WHERE semaine < ? ORDER BY semaine DESC LIMIT 1", (lundi,)
    ).fetchone()
    return dict(r) if r else None


def enregistrer(conn: sqlite3.Connection, lundi: str, valeurs: dict) -> None:
    """Crée la semaine si besoin, puis met à jour les champs donnés."""
    conn.execute("INSERT OR IGNORE INTO semaines (semaine) VALUES (?)", (lundi,))
    cols = [c for c in CHAMPS_SEMAINE if c in valeurs]
    if cols:
        conn.execute(
            f"UPDATE semaines SET {', '.join(f'{c} = ?' for c in cols)}, "
            "maj_le = datetime('now', 'localtime') WHERE semaine = ?",
            [*[valeurs[c] for c in cols], lundi],
        )


def compteurs(conn: sqlite3.Connection, debut: str, fin: str) -> dict:
    """Ce qui est déjà saisi entre `debut` et `fin` inclus (journal, séances, chrono, Pilotest)."""
    sommeil = conn.execute(
        "SELECT AVG(sommeil_min) FROM journal_quotidien "
        "WHERE date_entry BETWEEN ? AND ? AND sommeil_min IS NOT NULL",
        (debut, fin),
    ).fetchone()[0]
    seances = conn.execute(
        "SELECT COUNT(*) FROM journal_seances WHERE date_entry BETWEEN ? AND ? AND categorie != 'Kiné'",
        (debut, fin),
    ).fetchone()[0]
    par_domaine = dict(
        conn.execute(
            "SELECT domaine, SUM(COALESCE(duree_min, heures_manuelles * 60, 0)) FROM focus_sessions "
            "WHERE date_session BETWEEN ? AND ? AND domaine IN ('ecole', 'projet-perso') "
            "GROUP BY domaine",
            (debut, fin),
        ).fetchall()
    )
    pilotest = conn.execute(
        "SELECT COUNT(*) FROM pilotest_sessions WHERE date BETWEEN ? AND ?", (debut, fin)
    ).fetchone()[0]
    return {
        "sommeil": sommeil,
        "seances": seances,
        "revision": par_domaine.get("ecole") or 0,
        "projets": par_domaine.get("projet-perso") or 0,
        "pilotest": pilotest,
    }


def sessions_pilotest(conn: sqlite3.Connection, limite: int = 30) -> list[dict]:
    """Dernières sessions, de la plus récente à la plus ancienne."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM pilotest_sessions ORDER BY date DESC, id DESC LIMIT ?", (limite,)
        )
    ]


def ajouter_pilotest(
    conn: sqlite3.Connection,
    date: str,
    duree_min: int | None,
    score: float | None,
    notes: str | None,
) -> int:
    cur = conn.execute(
        "INSERT INTO pilotest_sessions (date, duree_min, score, notes) VALUES (?, ?, ?, ?)",
        (date, duree_min, score, notes),
    )
    return int(cur.lastrowid)


def supprimer_pilotest(conn: sqlite3.Connection, session_id: int) -> bool:
    return conn.execute("DELETE FROM pilotest_sessions WHERE id = ?", (session_id,)).rowcount > 0
