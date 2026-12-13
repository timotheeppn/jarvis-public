"""Page Sport de Jarvis : séances par catégorie, poids et sommeil (données du journal)."""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.repositories import journal as repo
from src.services import journal as journal_svc


def _periode(jour: dt.date, jours: int) -> dict:
    return journal_svc.resume(journal_svc.historique(jours, jour))


def tableau(jour: dt.date) -> dict:
    depuis14 = jour - dt.timedelta(days=13)
    entrees14 = {e["date_entry"]: e for e in journal_svc.historique(14, jour)}
    courbe = []
    for i in range(14):
        d = (depuis14 + dt.timedelta(days=i)).isoformat()
        e = entrees14.get(d) or {}
        courbe.append(
            {"date": d, "poids_kg": e.get("poids_kg"), "sommeil_min": e.get("sommeil_min")}
        )
    depuis30 = (jour - dt.timedelta(days=29)).isoformat()
    with db_session() as conn:
        recentes = [
            s for s in repo.seances_depuis(conn, depuis30) if s["date_entry"] <= jour.isoformat()
        ]
    return {
        "date": jour.isoformat(),
        "categories": list(journal_svc.CATEGORIES_SPORT),
        "kine": journal_svc.KINE,
        "semaine": _periode(jour, 7),
        "mois": _periode(jour, 30),
        "courbe": courbe,
        # Pesées irrégulières, sans limite de date (l'historique peut remonter à 2025) :
        # la courbe relie les points, le tableau permet d'en ajouter à n'importe quelle date.
        "pesees": journal_svc.pesees(),
        "seances": sorted(recentes, key=lambda s: (s["date_entry"], s["id"]), reverse=True),
    }


def ajouter_seance(date_entry: str | dt.date, saisie: dict) -> dict:
    """Ajoute une séance au jour donné (les autres séances et champs du journal sont gardés)."""
    jour = journal_svc.date_valide(date_entry)
    seance = journal_svc.normaliser_seances([saisie])
    if not seance:
        raise journal_svc.SaisieInvalide("Choisis une catégorie ou une durée.")
    # Le jour doit exister dans le journal pour que la séance compte dans les résumés.
    if journal_svc.lire(jour) is None:
        journal_svc.enregistrer(jour, {})
    with db_session() as conn:
        sid = repo.ajouter_seance(conn, jour, seance[0])
    return {"id": sid, "date_entry": jour, **seance[0]}


def supprimer_seance(seance_id: int) -> bool:
    with db_session() as conn:
        return repo.supprimer_seance(conn, seance_id)
