"""Page Bilan de Jarvis : semaine ou mois glissants, à partir des données déjà saisies."""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.services import budget as budget_svc
from src.services import epargne as epargne_svc
from src.services import journal as journal_svc
from src.services import objectifs as objectifs_svc
from src.services import suivis as suivis_svc

PERIODES = {"semaine": 7, "mois": 30}


class BilanInvalide(ValueError):
    pass


def _serie(jour: dt.date, jours: int) -> list[dict]:
    entrees = {e["date_entry"]: e for e in journal_svc.historique(jours, jour)}
    serie = []
    for i in range(jours):
        d = (jour - dt.timedelta(days=jours - 1 - i)).isoformat()
        e = entrees.get(d) or {}
        seances = e.get("seances", [])
        serie.append(
            {
                "date": d,
                "focus_min": e.get("focus_min") or 0,
                "sport_min": sum(
                    s["duree_min"] or 0 for s in seances if s["categorie"] != journal_svc.KINE
                ),
                "sommeil_min": e.get("sommeil_min"),
                "poids_kg": e.get("poids_kg"),
            }
        )
    return serie


def _totaux(serie: list[dict]) -> dict:
    sommeils = [p["sommeil_min"] for p in serie if p["sommeil_min"] is not None]
    poids = [p["poids_kg"] for p in serie if p["poids_kg"] is not None]
    return {
        "focus_min": sum(p["focus_min"] for p in serie),
        "sport_min": sum(p["sport_min"] for p in serie),
        "jours_sport": sum(1 for p in serie if p["sport_min"] > 0),
        "sommeil_moy_min": round(sum(sommeils) / len(sommeils)) if sommeils else None,
        "poids_debut": poids[0] if poids else None,
        "poids_fin": poids[-1] if poids else None,
    }


def bilan(periode: str, jour: dt.date) -> dict:
    if periode not in PERIODES:
        raise BilanInvalide(f"Période inconnue : {periode!r} (semaine ou mois).")
    n = PERIODES[periode]
    serie = _serie(jour, n)
    precedente = _serie(jour - dt.timedelta(days=n), n)
    objectifs = [o for o in objectifs_svc.liste_jarvis(jour) if o["statut"] == "actif"]
    budget = budget_svc.tableau(jour.isoformat()[:7], jour)
    with db_session() as conn:
        suivis = suivis_svc.series(conn, jour, n)
    return {
        "periode": periode,
        "jours": n,
        "debut": serie[0]["date"],
        "fin": serie[-1]["date"],
        "serie": serie,
        "suivis": suivis,
        "totaux": _totaux(serie),
        "precedent": _totaux(precedente),
        "objectifs": {
            "actifs": len(objectifs),
            "en_retard": sum(1 for o in objectifs if o["etat"] == "retard"),
            "depasses": sum(1 for o in objectifs if o["etat"] == "depasse"),
            "avancement_moyen": round(sum(o["avancement"] for o in objectifs) / len(objectifs), 3)
            if objectifs
            else None,
            "liste": [
                {
                    "id": o["id"],
                    "titre": o["titre"],
                    "avancement": o["avancement"],
                    "etat": o["etat"],
                }
                for o in objectifs
            ],
        },
        "budget": {
            "mois": budget["mois"],
            "depense_totale_centimes": budget["depense_totale_centimes"],
            "frais_fixes_centimes": budget["frais_fixes_centimes"],
            "epargne_centimes": budget["epargne_centimes"],
            "revenus_centimes": budget["revenus_centimes"],
            "projets": [
                {k: p[k] for k in ("nom", "cible_centimes", "couvert_centimes", "atteint_le")}
                for p in epargne_svc.etat(jour)["projets"]
            ],
        },
    }
