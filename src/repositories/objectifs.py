"""Requêtes sur les objectifs et leurs tâches."""

from __future__ import annotations

import sqlite3


def avec_compteurs(conn: sqlite3.Connection) -> list[dict]:
    """Objectifs non abandonnés avec leur nombre de tâches (hors annulées) et de tâches faites."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT o.*, "
            "  (SELECT COUNT(*) FROM taches t WHERE t.objectif_id = o.id AND t.statut != 'annule') AS nb_taches, "
            "  (SELECT COUNT(*) FROM taches t WHERE t.objectif_id = o.id AND t.statut = 'fait') AS nb_faites "
            "FROM objectifs o WHERE o.statut != 'abandonne' ORDER BY o.priorite, o.created_at"
        )
    ]


def un(conn: sqlite3.Connection, objectif_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM objectifs WHERE id = ?", (objectif_id,)).fetchone()
    return dict(r) if r else None


def modifier(conn: sqlite3.Connection, objectif_id: int, champs: dict) -> None:
    """Met à jour les colonnes données (noms déjà validés par l'appelant)."""
    if not champs:
        return
    cols = ", ".join(f"{c} = ?" for c in champs)
    conn.execute(
        f"UPDATE objectifs SET {cols}, updated_at = datetime('now', 'localtime') WHERE id = ?",
        (*champs.values(), objectif_id),
    )


def tache(conn: sqlite3.Connection, tache_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
    return dict(r) if r else None


def taches(conn: sqlite3.Connection, objectif_id: int) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM taches WHERE objectif_id=? AND statut != 'annule' "
            "ORDER BY priorite, created_at",
            (objectif_id,),
        )
    ]


def inserer(
    conn: sqlite3.Connection,
    titre: str,
    pilier: str,
    date_cible: str | None,
    description: str | None,
    priorite: int,
    domaine: str | None = None,
) -> int:
    cur = conn.execute(
        "INSERT INTO objectifs (titre, pilier, date_cible, description, priorite, domaine) "
        "VALUES (?,?,?,?,?,?)",
        (titre, pilier, date_cible, description, priorite, domaine),
    )
    return cur.lastrowid


# Tâche `t` dont le retard mérite une alerte : devoir, examen ou priorité 1, jamais une séance de
# révision (une séance ratée est redistribuée, et comptée dans les tendances).
IMPORTANTE = (
    "(t.genre IN ('devoir', 'examen') OR t.priorite = 1) "
    "AND t.id NOT IN (SELECT tache_id FROM revisions_taches)"
)


def taches_libres(conn: sqlite3.Connection) -> list[dict]:
    """Tâches rattachées à aucun objectif, devoirs et examens compris (`genre`, `cours` = code de
    l'UV, `important` : IMPORTANTE) : à faire, puis faites depuis moins de 7 jours. Les plus proches échéances d'abord,
    les tâches sans date ensuite."""
    return [
        {**dict(r), "important": bool(r["important"])}
        for r in conn.execute(
            f"SELECT t.*, c.code AS cours, {IMPORTANTE} AS important FROM taches t LEFT JOIN cours_ecole c ON c.id = t.cours_id "
            "WHERE t.objectif_id IS NULL AND (t.genre IS NULL OR t.genre IN ('devoir', 'examen')) "
            "AND (t.statut IN ('todo', 'en_cours') "
            "     OR (t.statut = 'fait' AND t.completed_at >= datetime('now', 'localtime', '-7 days'))) "
            "ORDER BY t.statut = 'fait', t.date_echeance IS NULL, t.date_echeance, t.priorite, "
            "t.created_at"
        )
    ]


def inserer_tache(
    conn: sqlite3.Connection,
    objectif_id: int | None,
    titre: str,
    priorite: int,
    date_echeance: str | None,
) -> int:
    cur = conn.execute(
        "INSERT INTO taches (titre, objectif_id, priorite, date_echeance) VALUES (?,?,?,?)",
        (titre, objectif_id, priorite, date_echeance),
    )
    return cur.lastrowid


def maj_statut_tache(conn: sqlite3.Connection, tache_id: int, fait: bool) -> None:
    if fait:
        conn.execute(
            "UPDATE taches SET statut='fait', completed_at=datetime('now') WHERE id=?",
            (tache_id,),
        )
    else:
        conn.execute("UPDATE taches SET statut='todo', completed_at=NULL WHERE id=?", (tache_id,))


def maj_echeance_tache(conn: sqlite3.Connection, tache_id: int, echeance: str | None) -> None:
    conn.execute("UPDATE taches SET date_echeance=? WHERE id=?", (echeance, tache_id))


def annuler_tache(conn: sqlite3.Connection, tache_id: int) -> None:
    conn.execute("UPDATE taches SET statut='annule' WHERE id=?", (tache_id,))
