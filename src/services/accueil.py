"""Données des cartes de l'accueil (une lecture pour les six cartes).

Chaque carte résume une page : on ne recalcule ici que ce qui n'est pas déjà servi par
`/aujourdhui` (journal du jour, progression, messages) ou `/objectifs`.
"""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.repositories.objectifs import IMPORTANTE
from src.services import mesures as mesures_svc
from src.services import projets as projets_svc
from src.services import sport as sport_svc


def cartes(jour: dt.date) -> dict:
    donnees = mesures_svc.series(jour)
    with db_session() as conn:
        devoirs = [
            dict(r)
            for r in conn.execute(
                f"SELECT t.id, t.titre, t.genre, {IMPORTANTE} AS important, "
                "substr(t.date_echeance, 1, 10) AS date, c.code AS cours "
                "FROM taches t LEFT JOIN cours_ecole c ON c.id = t.cours_id "
                "WHERE t.date_echeance IS NOT NULL AND t.statut NOT IN ('fait', 'annule') "
                "AND (t.genre IS NOT NULL OR t.objectif_id IS NULL) "
                "AND t.id NOT IN (SELECT tache_id FROM revisions_taches) "
                "AND NOT (coalesce(t.genre, '') = 'examen' AND substr(t.date_echeance, 1, 10) < ?) "
                "ORDER BY t.date_echeance, t.id",  # du plus proche au plus lointain
                (jour.isoformat(),),
            )
        ]
    for d in devoirs:
        d["important"] = bool(d["important"])
        d["jours_restants"] = (dt.date.fromisoformat(d["date"]) - jour).days
    todo = projets_svc.details(projets_svc.NLH)["todo"]
    return {
        "concentration": mesures_svc.concentration(jour, donnees),
        "sport": {
            "phrases": mesures_svc.tendances_sport(jour),
            "seances_7j": mesures_svc.mesurer("seances_semaine", 3, jour, donnees)["valeur"],
            "courbe": sport_svc.tableau(jour)["courbe"],  # poids et sommeil, 14 jours
        },
        "devoirs": devoirs,
        "nlh_todo": {
            "faites": sum(1 for t in todo if t["fait"]),
            "total": len(todo),
            "prochaines": [t for t in todo if not t["fait"]][:4],
        },
    }
