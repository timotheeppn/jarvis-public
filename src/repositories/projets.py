"""Requêtes sur les tables `projets`, `projet_phases` et `projet_taches`."""

from __future__ import annotations

import json
import sqlite3


def liste_par_statut(conn: sqlite3.Connection, statut: str) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM projets WHERE statut = ? ORDER BY created_at, id", (statut,)
        )
    ]


def progression(conn: sqlite3.Connection, projet_id: int) -> tuple[int, int]:
    """(tâches au total, tâches faites) d'un projet."""
    total, faites = conn.execute(
        """SELECT COUNT(t.id), COALESCE(SUM(t.fait), 0)
           FROM projet_taches t JOIN projet_phases ph ON ph.id = t.phase_id
           WHERE ph.projet_id = ?""",
        (projet_id,),
    ).fetchone()
    return total, faites


def taches_de_phase(conn: sqlite3.Connection, phase_id: int) -> list[dict]:
    return [
        dict(t)
        for t in conn.execute(
            "SELECT id, libelle, fait FROM projet_taches WHERE phase_id = ? ORDER BY ordre, id",
            (phase_id,),
        )
    ]


def phases_avec_progression(conn: sqlite3.Connection, projet_id: int) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            """SELECT ph.id, ph.titre,
                      COUNT(t.id) AS total, COALESCE(SUM(t.fait), 0) AS faites
               FROM projet_phases ph LEFT JOIN projet_taches t ON t.phase_id = ph.id
               WHERE ph.projet_id = ? GROUP BY ph.id ORDER BY ph.ordre, ph.id""",
            (projet_id,),
        )
    ]


def cocher_tache(conn: sqlite3.Connection, tache_id: int, fait: bool) -> None:
    conn.execute(
        "UPDATE projet_taches SET fait = ?, "
        "done_at = CASE WHEN ? THEN datetime('now', 'localtime') END WHERE id = ?",
        (int(fait), int(fait), tache_id),
    )
    conn.execute(
        "UPDATE projets SET updated_at = datetime('now', 'localtime') WHERE id = "
        "(SELECT ph.projet_id FROM projet_taches t JOIN projet_phases ph ON ph.id = t.phase_id "
        "WHERE t.id = ?)",
        (tache_id,),
    )


def inserer_projet(
    conn: sqlite3.Connection, titre: str, description: str | None, objectif_id: int | None
) -> int:
    cur = conn.execute(
        "INSERT INTO projets (titre, description, objectif_id) VALUES (?, ?, ?)",
        (titre, description, objectif_id),
    )
    return int(cur.lastrowid)


def inserer_phase(
    conn: sqlite3.Connection,
    projet_id: int,
    titre: str,
    objectif: str | None,
    prochaine_etape: str | None,
    notes: list[tuple[str, str]] | None,
) -> int:
    """Ajoute la phase en dernière position du projet."""
    ordre = conn.execute(
        "SELECT COALESCE(MAX(ordre), 0) + 1 FROM projet_phases WHERE projet_id = ?",
        (projet_id,),
    ).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO projet_phases (projet_id, ordre, titre, objectif, prochaine_etape, "
        "notes_json) VALUES (?, ?, ?, ?, ?, ?)",
        (
            projet_id,
            ordre,
            titre,
            objectif,
            prochaine_etape,
            json.dumps(notes, ensure_ascii=False) if notes else None,
        ),
    )
    return int(cur.lastrowid)


def inserer_tache(conn: sqlite3.Connection, phase_id: int, libelle: str, fait: bool) -> int:
    """Ajoute la tâche en dernière position de la phase."""
    ordre = conn.execute(
        "SELECT COALESCE(MAX(ordre), 0) + 1 FROM projet_taches WHERE phase_id = ?",
        (phase_id,),
    ).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO projet_taches (phase_id, ordre, libelle, fait) VALUES (?, ?, ?, ?)",
        (phase_id, ordre, libelle, int(fait)),
    )
    return int(cur.lastrowid)


def maj_statut(conn: sqlite3.Connection, projet_id: int, statut: str) -> None:
    conn.execute(
        "UPDATE projets SET statut = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
        (statut, projet_id),
    )


# ─── Liens rapides et notes datées (page Projet perso de Jarvis) ─────


def liens(conn: sqlite3.Connection, projet: str) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM projet_liens WHERE projet = ? ORDER BY ordre, id", (projet,)
        )
    ]


def lien(conn: sqlite3.Connection, lien_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM projet_liens WHERE id = ?", (lien_id,)).fetchone()
    return dict(r) if r else None


def ajouter_lien(conn: sqlite3.Connection, projet: str, titre: str, url: str) -> int:
    ordre = conn.execute(
        "SELECT COALESCE(MAX(ordre), 0) + 1 FROM projet_liens WHERE projet = ?", (projet,)
    ).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO projet_liens (projet, titre, url, ordre) VALUES (?, ?, ?, ?)",
        (projet, titre, url, ordre),
    )
    return int(cur.lastrowid)


def modifier_lien(conn: sqlite3.Connection, lien_id: int, titre: str, url: str) -> None:
    conn.execute("UPDATE projet_liens SET titre = ?, url = ? WHERE id = ?", (titre, url, lien_id))


def supprimer_lien(conn: sqlite3.Connection, lien_id: int) -> bool:
    return conn.execute("DELETE FROM projet_liens WHERE id = ?", (lien_id,)).rowcount > 0


def notes(conn: sqlite3.Connection, projet: str) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM projet_notes WHERE projet = ? ORDER BY date_note DESC, id DESC",
            (projet,),
        )
    ]


def ajouter_note(conn: sqlite3.Connection, projet: str, date_note: str, texte: str) -> int:
    cur = conn.execute(
        "INSERT INTO projet_notes (projet, date_note, texte) VALUES (?, ?, ?)",
        (projet, date_note, texte),
    )
    return int(cur.lastrowid)


def supprimer_note(conn: sqlite3.Connection, note_id: int) -> bool:
    return conn.execute("DELETE FROM projet_notes WHERE id = ?", (note_id,)).rowcount > 0


def un_projet(conn: sqlite3.Connection, projet_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM projets WHERE id = ?", (projet_id,)).fetchone()
    return dict(r) if r else None


def phase(conn: sqlite3.Connection, phase_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM projet_phases WHERE id = ?", (phase_id,)).fetchone()
    return dict(r) if r else None


def tache_existe(conn: sqlite3.Connection, tache_id: int) -> bool:
    return (
        conn.execute("SELECT 1 FROM projet_taches WHERE id = ?", (tache_id,)).fetchone() is not None
    )


def todo(conn: sqlite3.Connection, projet: str) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, section, ordre, libelle, fait FROM projet_todo WHERE projet = ? ORDER BY ordre",
            (projet,),
        )
    ]


def cocher_todo(conn: sqlite3.Connection, todo_id: int, fait: bool) -> bool:
    return (
        conn.execute("UPDATE projet_todo SET fait = ? WHERE id = ?", (int(fait), todo_id)).rowcount
        > 0
    )
