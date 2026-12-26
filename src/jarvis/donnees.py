"""Lecture en base de ce dont le compagnon a besoin (une seule connexion)."""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.repositories import journal as journal_repo
from src.repositories import pilote as pilote_repo
from src.repositories.objectifs import IMPORTANTE


def charger(jour: dt.date) -> dict:
    hier = jour - dt.timedelta(days=1)
    with db_session() as conn:
        aujourdhui = journal_repo.lire(conn, jour.isoformat())
        semaine = journal_repo.historique(conn, (jour - dt.timedelta(days=6)).isoformat())
        seances = journal_repo.seances_depuis(conn, (jour - dt.timedelta(days=30)).isoformat())
        objectifs = [
            dict(r)
            for r in conn.execute(
                "SELECT o.*, "
                "  (SELECT COUNT(*) FROM taches t WHERE t.objectif_id = o.id AND t.statut != 'annule') AS nb_taches, "
                "  (SELECT COUNT(*) FROM taches t WHERE t.objectif_id = o.id AND t.statut = 'fait') AS nb_faites "
                "FROM objectifs o WHERE o.statut = 'actif'"
            )
        ]
        taches = [
            dict(r)
            for r in conn.execute(
                f"SELECT t.id, t.titre, t.statut, t.date_echeance, {IMPORTANTE} AS important "
                "FROM taches t WHERE date_echeance IS NOT NULL AND statut NOT IN ('fait', 'annule') "
                "AND substr(date_echeance, 1, 10) <= ?",
                (jour.isoformat(),),
            )
        ]
        return {
            "aujourdhui": aujourdhui,
            "hier": journal_repo.lire(conn, hier.isoformat()),
            "semaine": semaine,
            "seances": seances,
            "objectifs": objectifs,
            "taches": taches,
            "programmes": pilote_repo.programmes(conn),
        }
