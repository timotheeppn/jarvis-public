"""Examens à venir : à quelle UV ils se rapportent, quel jour et à quelle heure.

Un examen est une tâche (`genre = 'examen'`), souvent sans heure enregistrée : elle est alors lue
dans le titre (« Final MA10 14h », « final 11H 13H », « Final 08:00–10:00 »). L'UV vient du cours
relié ou, à défaut, du titre."""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from dataclasses import dataclass

DUREE_DEFAUT = 120  # minutes, quand seule l'heure de début est connue
_HEURE = re.compile(r"\b(\d{1,2})\s*(?:h|:)(?:\s*([0-5]\d)(?!\d|\s*[h:]))?", re.I)
_OUVERTURE, _FERMETURE = 7 * 60, 22 * 60  # « (2 h) » est une durée, pas une heure d'examen


@dataclass(frozen=True)
class Examen:
    texte: str  # titre et code du cours, en majuscules
    date: str
    debut: int | None  # minutes depuis minuit
    fin: int | None

    def concerne(self, uv: str) -> bool:
        return cite(uv, self.texte)


def cite(uv: str, texte: str) -> bool:
    """`texte` : en majuscules."""
    return bool(re.search(rf"\b{re.escape(uv.upper())}\b", texte))


def horaire(titre: str) -> tuple[int, int] | None:
    """(début, fin) en minutes, lus dans un titre."""
    heures = [int(h) * 60 + int(m or 0) for h, m in _HEURE.findall(titre)]
    heures = [m for m in heures if _OUVERTURE <= m <= _FERMETURE]
    if not heures:
        return None
    debut = heures[0]
    fin = heures[1] if len(heures) > 1 and heures[1] > debut else debut + DUREE_DEFAUT
    return debut, fin


def _minutes(heure: str) -> int:
    return int(heure[:2]) * 60 + int(heure[3:5])


def a_venir(conn: sqlite3.Connection, jour: dt.date) -> list[Examen]:
    """Examens ouverts à partir de `jour`, par date."""
    trouves = []
    for r in conn.execute(
        "SELECT t.titre, substr(t.date_echeance, 1, 10) AS date, t.heure_debut, t.heure_fin, c.code "
        "FROM taches t LEFT JOIN cours_ecole c ON c.id = t.cours_id "
        "WHERE t.genre = 'examen' AND t.statut IN ('todo', 'en_cours') "
        "AND substr(t.date_echeance, 1, 10) >= ? ORDER BY t.date_echeance, t.id",
        (jour.isoformat(),),
    ):
        if r["heure_debut"]:
            debut = _minutes(r["heure_debut"])
            fin = _minutes(r["heure_fin"]) if r["heure_fin"] else debut + DUREE_DEFAUT
        else:
            debut, fin = horaire(r["titre"]) or (None, None)
        texte = f"{r['titre']} {r['code'] or ''}".upper()
        trouves.append(Examen(texte, r["date"], debut, fin))
    return trouves


def dates(conn: sqlite3.Connection, jour: dt.date, uvs: set[str]) -> dict[str, str]:
    """UV → date de son dernier examen à venir."""
    return {uv: e.date for e in a_venir(conn, jour) for uv in uvs if e.concerne(uv)}


def passes(conn: sqlite3.Connection, jour: dt.date, uvs: set[str], depuis: str) -> set[str]:
    """UV dont l'examen a eu lieu entre `depuis` et la veille de `jour`, sans autre examen à venir."""
    textes = [
        f"{r['titre']} {r['code'] or ''}".upper()
        for r in conn.execute(
            "SELECT t.titre, c.code FROM taches t LEFT JOIN cours_ecole c ON c.id = t.cours_id "
            "WHERE t.genre = 'examen' AND t.statut != 'annule' "
            "AND substr(t.date_echeance, 1, 10) >= ? AND substr(t.date_echeance, 1, 10) < ?",
            (depuis, jour.isoformat()),
        )
    ]
    return {uv for uv in uvs if any(cite(uv, t) for t in textes)} - dates(conn, jour, uvs).keys()
