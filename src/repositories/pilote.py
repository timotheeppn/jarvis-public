"""Requêtes du projet pilote : programmes cadets et étapes."""

from __future__ import annotations

import sqlite3

CHAMPS_PROGRAMME = (
    "nom",
    "organisme",
    "pays",
    "url",
    "statut",
    "ouverture",
    "date_limite",
    "financement",
    "langue",
    "conditions",
    "notes",
)


def programmes(conn: sqlite3.Connection) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT p.*, "
            "  (SELECT COUNT(*) FROM pilote_etapes e WHERE e.programme_id = p.id) AS nb_etapes, "
            "  (SELECT COUNT(*) FROM pilote_etapes e WHERE e.programme_id = p.id AND e.fait) AS nb_faites "
            "FROM pilote_programmes p "
            "ORDER BY date_limite IS NULL, date_limite, nom"
        )
    ]


def creer_programme(conn: sqlite3.Connection, valeurs: dict) -> int:
    cols = [c for c in CHAMPS_PROGRAMME if c in valeurs]
    cur = conn.execute(
        f"INSERT INTO pilote_programmes ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
        [valeurs[c] for c in cols],
    )
    return int(cur.lastrowid)


def modifier_programme(conn: sqlite3.Connection, programme_id: int, valeurs: dict) -> None:
    cols = [c for c in CHAMPS_PROGRAMME if c in valeurs]
    conn.execute(
        f"UPDATE pilote_programmes SET {', '.join(f'{c} = ?' for c in cols)}, "
        "maj_le = datetime('now', 'localtime') WHERE id = ?",
        [*[valeurs[c] for c in cols], programme_id],
    )


def etapes(conn: sqlite3.Connection, programme_id: int | None) -> list[dict]:
    if programme_id is None:
        rows = conn.execute(
            "SELECT * FROM pilote_etapes WHERE programme_id IS NULL ORDER BY ordre, id"
        )
    else:
        rows = conn.execute(
            "SELECT * FROM pilote_etapes WHERE programme_id = ? ORDER BY ordre, id", (programme_id,)
        )
    return [dict(r) for r in rows]


def ajouter_etape(
    conn: sqlite3.Connection, programme_id: int | None, titre: str, echeance: str | None
) -> int:
    ordre = conn.execute(
        "SELECT COALESCE(MAX(ordre), 0) + 1 FROM pilote_etapes WHERE programme_id IS ?",
        (programme_id,),
    ).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO pilote_etapes (programme_id, titre, echeance, ordre) VALUES (?, ?, ?, ?)",
        (programme_id, titre, echeance, ordre),
    )
    return int(cur.lastrowid)


def cocher_etape(conn: sqlite3.Connection, etape_id: int, fait: bool) -> None:
    conn.execute("UPDATE pilote_etapes SET fait = ? WHERE id = ?", (int(fait), etape_id))


def supprimer_etape(conn: sqlite3.Connection, etape_id: int) -> None:
    conn.execute("DELETE FROM pilote_etapes WHERE id = ?", (etape_id,))


def liens(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM pilote_liens ORDER BY ordre, id")]


def ajouter_lien(
    conn: sqlite3.Connection, titre: str, url: str | None, categorie: str, notes: str | None
) -> int:
    ordre = conn.execute("SELECT COALESCE(MAX(ordre), 0) + 1 FROM pilote_liens").fetchone()[0]
    cur = conn.execute(
        "INSERT INTO pilote_liens (titre, url, categorie, notes, ordre) VALUES (?, ?, ?, ?, ?)",
        (titre, url, categorie, notes, ordre),
    )
    return int(cur.lastrowid)


def supprimer_lien(conn: sqlite3.Connection, lien_id: int) -> None:
    conn.execute("DELETE FROM pilote_liens WHERE id = ?", (lien_id,))
