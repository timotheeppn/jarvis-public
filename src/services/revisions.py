"""Plans de révisions : chaque jour, les séances prévues deviennent des tâches du jour.

Un plan est un fichier JSON dans `data/revisions/` (hors dépôt : il est personnel), ou dans le
dossier `JARVIS_REVISIONS` :

    {"nom": "Révisions A26", "source": "<lien>", "jours": [
      {"date": "2026-12-08", "taches": [
        {"id": "2026-12-08-0", "uv": "AI03", "titre": "Fiche : types de tests…", "heures": 1.5}]}]}

Chaque jour (boucle de `journee.py`, et au démarrage de l'API), les séances du jour sont créées dans `taches`, une seule
fois chacune (`revisions_taches` garde l'identifiant de l'élément du plan) : « AI03 · Fiche : types
de tests… (1 h 30) », échéance le jour même. Elles s'affichent dans les tâches de Jarvis et, si
l'agenda Radicale est actif, dans la liste « École » de l'app Rappels. Un jour manqué (PC éteint)
n'est pas rattrapé : la règle du plan est de reprendre le planning du jour.

La boucle quotidienne (`journee.py`) n'est active que si `JARVIS_QUOTIDIEN=1` (posé par
scripts/jarvis-launch.sh) : tests et e2e n'y touchent pas.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import sqlite3
from pathlib import Path

from src.repositories import objectifs as repo

log = logging.getLogger(__name__)

_DOSSIER_DEFAUT = Path(__file__).resolve().parents[2] / "data" / "revisions"


def dossier() -> Path:
    return Path(os.environ.get("JARVIS_REVISIONS") or _DOSSIER_DEFAUT)


def plans() -> dict[str, dict]:
    """Plans lisibles du dossier, par nom de fichier (sans .json). Un fichier illisible est ignoré."""
    trouves = {}
    for chemin in sorted(dossier().glob("*.json")):
        try:
            trouves[chemin.stem] = json.loads(chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            log.warning("Plan de révisions illisible : %s (%s)", chemin, exc)
    return trouves


def duree(heures: float) -> str:
    """1.5 → « 1 h 30 », 2 → « 2 h », 0.25 → « 15 min »."""
    minutes = round(heures * 60)
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h" + (f" {minutes % 60:02d}" if minutes % 60 else "")


def titre_seance(element: dict) -> str:
    """« AI03 · Fiche… (1 h 30) » ; sans durée répétée si le titre la dit (« 15 min d'anglais »)."""
    temps = duree(element["heures"])
    suffixe = "" if temps in element["titre"] else f" ({temps})"
    return f"{element['uv']} · {element['titre']}{suffixe}"[:200]


def creer_taches_du_jour(
    conn: sqlite3.Connection, jour: dt.date, plans_charges: dict[str, dict] | None = None
) -> int:
    """Crée les séances de `jour` de chaque plan (une seule fois chacune). Renvoie leur nombre."""
    creees = 0
    for nom, plan in (plans() if plans_charges is None else plans_charges).items():
        for j in plan.get("jours", []):
            if j.get("date") != jour.isoformat():
                continue
            for element in j.get("taches", []):
                deja = conn.execute(
                    "SELECT 1 FROM revisions_taches WHERE plan = ? AND element = ?",
                    (nom, element["id"]),
                ).fetchone()
                if deja:
                    continue
                tid = repo.inserer_tache(conn, None, titre_seance(element), 2, jour.isoformat())
                conn.execute(
                    "INSERT INTO revisions_taches (plan, element, tache_id) VALUES (?, ?, ?)",
                    (nom, element["id"], tid),
                )
                creees += 1
    return creees


def resume(
    conn: sqlite3.Connection, jour: dt.date, plans_charges: dict[str, dict] | None = None
) -> list[dict]:
    """Avancement de chaque plan pour la page École : lien vers le plan (`source`, https
    seulement), séances faites sur le total, séances du jour cochées ou non, dernier jour."""
    faites = {
        (r["plan"], r["element"]): r["statut"] == "fait"
        for r in conn.execute(
            "SELECT r.plan, r.element, t.statut FROM revisions_taches r "
            "JOIN taches t ON t.id = r.tache_id"
        )
    }
    resumes = []
    for nom, plan in (plans() if plans_charges is None else plans_charges).items():
        jours = plan.get("jours", [])
        elements = [(j.get("date"), e) for j in jours for e in j.get("taches", [])]
        source = plan.get("source") or ""
        resumes.append(
            {
                "plan": nom,
                "nom": plan.get("nom") or nom,
                "source": source if source.startswith("https://") else None,
                "total": len(elements),
                "faites": sum(1 for _, e in elements if faites.get((nom, e["id"]))),
                "fin": max((d for d, _ in elements if d), default=None),
                "aujourdhui": [
                    {"titre": titre_seance(e), "fait": faites.get((nom, e["id"]), False)}
                    for d, e in elements
                    if d == jour.isoformat()
                ],
            }
        )
    return resumes
