"""Page École de Jarvis : cours (`cours_ecole`), devoirs et examens (`taches`), notions du journal.

Les devoirs et examens sont des tâches avec une échéance : le compagnon les rappelle donc déjà dans
les « tâches du jour ». Un examen garde sa note une fois passé.
"""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.services import journal as journal_svc
from src.services import revisions

GENRES = ("devoir", "examen")


class EcoleInvalide(ValueError):
    pass


def _texte(valeur: str | None, nom: str, maxi: int = 200) -> str:
    texte = (valeur or "").strip()
    if not texte:
        raise EcoleInvalide(f"{nom} : obligatoire.")
    if len(texte) > maxi:
        raise EcoleInvalide(f"{nom} : {maxi} caractères au plus.")
    return texte


def _date(valeur: str | None, nom: str) -> str:
    try:
        return dt.date.fromisoformat(str(valeur or "").strip()).isoformat()
    except ValueError as exc:
        raise EcoleInvalide(f"{nom} invalide : {valeur!r} (format AAAA-MM-JJ)") from exc


def tableau(jour: dt.date) -> dict:
    with db_session() as conn:
        cours = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM cours_ecole WHERE semestre IS NOT NULL "
                "ORDER BY en_cours DESC, semestre DESC, code"
            )
        ]
        travaux = [
            dict(r)
            for r in conn.execute(
                "SELECT t.id, t.titre, t.genre, t.statut, t.date_echeance, t.note_obtenue, t.cours_id, "
                "       c.code AS cours_code, c.intitule AS cours_intitule "
                "FROM taches t LEFT JOIN cours_ecole c ON c.id = t.cours_id "
                "WHERE t.genre IN ('devoir', 'examen') AND t.statut != 'annule' "
                "ORDER BY t.date_echeance, t.id"
            )
        ]
        plans_revisions = revisions.resume(conn, jour)
    for t in travaux:
        t["jours_restants"] = (
            (dt.date.fromisoformat(t["date_echeance"][:10]) - jour).days
            if t["date_echeance"]
            else None
        )
    notions = [
        {"date": e["date_entry"], "notions": e["notions"]}
        for e in journal_svc.historique(30, jour)
        if e.get("notions")
    ]
    return {
        "cours": cours,
        "devoirs": [t for t in travaux if t["genre"] == "devoir"],
        "examens": [t for t in travaux if t["genre"] == "examen"],
        "notions": sorted(notions, key=lambda n: n["date"], reverse=True),
        "revisions": plans_revisions,
    }


def ajouter_cours(code: str, intitule: str, semestre: str) -> int:
    code = _texte(code, "Code du cours", 20).upper()
    intitule, semestre = _texte(intitule, "Intitulé"), _texte(semestre, "Semestre", 40)
    with db_session() as conn:
        if conn.execute(
            "SELECT 1 FROM cours_ecole WHERE semestre = ? AND code = ?", (semestre, code)
        ).fetchone():
            raise EcoleInvalide(f"Le cours {code} existe déjà pour {semestre}.")
        cur = conn.execute(
            "INSERT INTO cours_ecole (semestre, code, intitule, en_cours) VALUES (?, ?, ?, 1)",
            (semestre, code, intitule),
        )
        return int(cur.lastrowid)


def modifier_cours(cours_id: int, en_cours: bool | None, note: str | None) -> bool:
    with db_session() as conn:
        if not conn.execute("SELECT 1 FROM cours_ecole WHERE id = ?", (cours_id,)).fetchone():
            return False
        if en_cours is not None:
            conn.execute(
                "UPDATE cours_ecole SET en_cours = ? WHERE id = ?", (int(en_cours), cours_id)
            )
        if note is not None:
            conn.execute(
                "UPDATE cours_ecole SET note = ? WHERE id = ?", (note.strip() or None, cours_id)
            )
        return True


def ajouter_travail(genre: str, titre: str, date_echeance: str, cours_id: int | None) -> int:
    if genre not in GENRES:
        raise EcoleInvalide(f"Type inconnu : {genre!r} (devoir ou examen).")
    titre = _texte(titre, "Intitulé")
    echeance = _date(date_echeance, "Date")
    with db_session() as conn:
        if (
            cours_id is not None
            and not conn.execute("SELECT 1 FROM cours_ecole WHERE id = ?", (cours_id,)).fetchone()
        ):
            raise EcoleInvalide("Cours introuvable.")
        cur = conn.execute(
            "INSERT INTO taches (titre, priorite, date_echeance, cours_id, genre) VALUES (?, 2, ?, ?, ?)",
            (titre, echeance, cours_id, genre),
        )
        return int(cur.lastrowid)


def maj_travail(travail_id: int, fait: bool | None, note: str | None) -> bool:
    with db_session() as conn:
        if not conn.execute(
            "SELECT 1 FROM taches WHERE id = ? AND genre IN ('devoir', 'examen')", (travail_id,)
        ).fetchone():
            return False
        if fait is not None:
            if fait:
                conn.execute(
                    "UPDATE taches SET statut = 'fait', completed_at = datetime('now') WHERE id = ?",
                    (travail_id,),
                )
            else:
                conn.execute(
                    "UPDATE taches SET statut = 'todo', completed_at = NULL WHERE id = ?",
                    (travail_id,),
                )
        if note is not None:
            if len(note) > 20:
                raise EcoleInvalide("Note : 20 caractères au plus (ex. 15/20).")
            conn.execute(
                "UPDATE taches SET note_obtenue = ? WHERE id = ?",
                (note.strip() or None, travail_id),
            )
        return True


def supprimer_travail(travail_id: int) -> bool:
    with db_session() as conn:
        return (
            conn.execute(
                "UPDATE taches SET statut = 'annule' WHERE id = ? AND genre IN ('devoir', 'examen')",
                (travail_id,),
            ).rowcount
            > 0
        )


def noter_revision(uv: str, date: str, minutes: int, aujourdhui: dt.date) -> None:
    """Temps révisé un jour pour une UV du plan de révisions (total du jour)."""
    jour = dt.date.fromisoformat(_date(date, "Date"))
    with db_session() as conn:
        try:
            revisions.noter(conn, uv, jour, minutes, aujourdhui)
        except revisions.RevisionInvalide as exc:
            raise EcoleInvalide(str(exc)) from exc
