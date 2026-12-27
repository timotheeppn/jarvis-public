"""Plans de révisions : chaque jour, les séances prévues deviennent des tâches du jour.

Un plan est un fichier JSON dans `data/revisions/` (hors dépôt : il est personnel), ou dans le
dossier `JARVIS_REVISIONS` :

    {"nom": "Révisions A26", "source": "<lien>", "jours": [
      {"date": "2026-12-08", "taches": [
        {"id": "2026-12-08-0", "uv": "AI03", "titre": "Fiche : types de tests…", "heures": 1.5}]}]}

Une UV qui a deux codes se déclare avec `"alias": {"RE10": "MA10"}` : tout ce qui porte le premier
compte pour le second.

Chaque matin à 6 h (boucle de `journee.py`), les séances du jour sont créées dans `taches`, une
seule fois : « AI03 · Fiche : types de tests… (1 h 30) », échéance le jour même. Elles s'affichent
dans les tâches de Jarvis et, si l'agenda Radicale est actif, dans la liste « École » de l'app Rappels.

Le plan suit ce que Tim fait vraiment. Les séances des jours passés restées ouvertes sont retirées,
et si du travail manque, les créneaux restants sont redistribués (`plan_revisions.py`). Ce qui est
fait, par jour et par UV (`bilan`) :
- les séances cochées et ce que Tim déclare (« j'ai fait 1 h de MA10 hier », `revisions_faites`) :
  le plus grand des deux, pour ne pas compter deux fois ;
- à défaut, le chrono en domaine École, si le journal du jour cite une ou plusieurs UV du plan. S'il
  n'en cite aucune, Jarvis demande laquelle c'était.

La boucle quotidienne (`journee.py`) n'est active que si `JARVIS_QUOTIDIEN=1` (posé par
scripts/jarvis-launch.sh) : tests et e2e n'y touchent pas.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from src.repositories import objectifs as repo
from src.services import examens
from src.services import plan_revisions as calcul

log = logging.getLogger(__name__)

JOURS_QUESTION = 7  # on ne demande plus rien sur des jours plus anciens
MINUTES_SIGNE = 25  # chrono École d'un jour, en dessous : pas un signe de révision
MINUTES_MAX = 12 * 60
JOURS_MONTRES = 5

_DOSSIER_DEFAUT = Path(__file__).resolve().parents[2] / "data" / "revisions"


def dossier() -> Path:
    return Path(os.environ.get("JARVIS_REVISIONS") or _DOSSIER_DEFAUT)


def _alias(plan: dict) -> dict[str, str]:
    return plan.get("alias") or {}


def _unifier(plan: dict) -> dict:
    """Le plan avec un seul code par UV (`alias`)."""
    for jour in plan.get("jours", []):
        for e in jour.get("taches", []):
            e["uv"] = _alias(plan).get(e["uv"], e["uv"])
    return plan


def plans() -> dict[str, dict]:
    """Plans lisibles du dossier, par nom de fichier (sans .json). Un fichier illisible est ignoré."""
    trouves = {}
    for chemin in sorted(dossier().glob("*.json")):
        try:
            trouves[chemin.stem] = _unifier(json.loads(chemin.read_text(encoding="utf-8")))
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


class RevisionInvalide(ValueError):
    """Saisie refusée ; le message est montré tel quel."""


# ── Ce qui a été fait ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Bilan:
    faits: dict[str, int]  # UV → minutes
    a_preciser: list[dict]  # jours récents avec du chrono École, sans savoir pour quelle UV


def _codes(texte: str, uvs: set[str]) -> list[str]:
    return [uv for uv in sorted(uvs) if re.search(rf"\b{re.escape(uv)}\b", texte, re.I)]


def bilan(conn: sqlite3.Connection, nom: str, plan: dict, jusqu_au: dt.date) -> Bilan:
    """Minutes faites par UV du début du plan à `jusqu_au` inclus."""
    par_id = {e["id"]: (d, e) for d, e in calcul.elements(plan)}
    uvs, alias = set(calcul.prevu(plan)), _alias(plan)
    debut, fin = min((d for d, _ in par_id.values()), default="9999"), jusqu_au.isoformat()
    coches: dict[tuple[str, str], int] = defaultdict(int)
    for r in conn.execute(
        "SELECT r.element, r.jour, r.uv, r.minutes FROM revisions_taches r "
        "JOIN taches t ON t.id = r.tache_id WHERE r.plan = ? AND t.statut = 'fait'",
        (nom,),
    ):
        jour, uv, mins = r["jour"], r["uv"], r["minutes"]
        if r["element"] in par_id:  # séance du plan d'origine (les anciennes n'ont pas uv/minutes)
            d, e = par_id[r["element"]]
            jour, uv, mins = jour or d, e["uv"], calcul.minutes(e)
        uv = alias.get(uv, uv)
        if uv in uvs and mins and mins > calcul.COURT and (jour or "") <= fin:
            coches[jour, uv] += mins
    declares: dict[tuple[str, str], int] = defaultdict(int)
    for r in conn.execute(
        "SELECT uv, date, minutes FROM revisions_faites WHERE date BETWEEN ? AND ?", (debut, fin)
    ):
        if (uv := alias.get(r["uv"], r["uv"])) in uvs:
            declares[r["date"], uv] += r["minutes"]
    total = {c: max(coches.get(c, 0), declares.get(c, 0)) for c in {*coches, *declares}}

    connus = {jour for jour, _ in total}
    a_preciser = []
    recents = (jusqu_au - dt.timedelta(days=JOURS_QUESTION - 1)).isoformat()
    for r in conn.execute(
        "SELECT f.date_session AS jour, round(sum(f.duree_min)) AS mins, "
        "       coalesce(j.travail_redige, '') || ' ' || coalesce(j.notions, '') AS texte "
        "FROM focus_sessions f LEFT JOIN journal_quotidien j ON j.date_entry = f.date_session "
        "WHERE f.domaine = 'ecole' AND f.date_session BETWEEN ? AND ? "
        "GROUP BY f.date_session HAVING mins >= ? ORDER BY f.date_session",
        (debut, fin, MINUTES_SIGNE),
    ):
        if r["jour"] in connus:
            continue
        if cites := {alias.get(c, c) for c in _codes(r["texte"], uvs | alias.keys())} & uvs:
            for uv in cites:
                total[r["jour"], uv] = int(r["mins"]) // len(cites)
        elif r["jour"] >= recents:
            a_preciser.append({"date": r["jour"], "minutes": int(r["mins"])})
    faits: dict[str, int] = defaultdict(int)
    for (_, uv), mins in total.items():
        faits[uv] += mins
    return Bilan(dict(faits), a_preciser)


def noter(conn: sqlite3.Connection, uv: str, jour: dt.date, minutes: int, aujourdhui: dt.date,
          plans_charges: dict[str, dict] | None = None) -> bool:  # fmt: skip
    """« J'ai fait 1 h de MA10 hier » : total du jour pour cette UV (0 l'efface). Une séance du jour
    encore ouverte est cochée si le temps y suffit. False si rien ne change."""
    uv = uv.strip().upper()
    connues = {}
    for plan in (plans() if plans_charges is None else plans_charges).values():
        debut = min((d for d, _ in calcul.elements(plan)), default="")
        for code in calcul.prevu(plan):
            connues[code.upper()] = (code, min(debut, connues.get(code.upper(), ("", debut))[1]))
        for code, uv_du_plan in _alias(plan).items():
            if uv_du_plan.upper() in connues:
                connues[code.upper()] = connues[uv_du_plan.upper()]
    if uv not in connues:
        liste = ", ".join(sorted({c for c, _ in connues.values()})) or "aucun plan en cours"
        raise RevisionInvalide(f"UV inconnue dans ton plan de révisions ({liste}).")
    code, debut = connues[uv]
    if not debut <= jour.isoformat() <= aujourdhui.isoformat():
        raise RevisionInvalide("Date attendue : entre le début du plan et aujourd'hui.")
    if not 0 <= minutes <= MINUTES_MAX:
        raise RevisionInvalide("Durée attendue : 12 h par jour au plus.")
    cle = (code, jour.isoformat())
    avant = conn.execute(
        "SELECT minutes FROM revisions_faites WHERE uv = ? AND date = ?", cle
    ).fetchone()
    if (avant["minutes"] if avant else 0) == minutes:
        return False
    if minutes == 0:
        conn.execute("DELETE FROM revisions_faites WHERE uv = ? AND date = ?", cle)
        return True
    conn.execute(
        "INSERT INTO revisions_faites (uv, date, minutes) VALUES (?, ?, ?) "
        "ON CONFLICT(uv, date) DO UPDATE SET minutes = excluded.minutes",
        (*cle, minutes),
    )
    reste = minutes
    for r in conn.execute(
        "SELECT r.tache_id, r.minutes, t.statut FROM revisions_taches r "
        "JOIN taches t ON t.id = r.tache_id WHERE r.uv = ? AND r.jour = ? AND r.minutes > ? "
        "AND t.statut IN ('todo', 'en_cours', 'fait') ORDER BY t.statut != 'fait', r.tache_id",
        (*cle, calcul.COURT),
    ).fetchall():
        if reste >= 0.75 * r["minutes"]:
            if r["statut"] != "fait":
                repo.maj_statut_tache(conn, r["tache_id"], True)
            reste -= r["minutes"]
    return True


# ── Séances du jour ────────────────────────────────────────────────────────────


def _retirer_ratees(conn: sqlite3.Connection, nom: str, plan: dict, jour: dt.date) -> None:
    """Retire les séances ouvertes des jours passés. Celles que Tim a repoussées (échéance à venir)
    et les éléments à faire une seule fois restent, sauf si l'examen de leur UV est passé."""
    uv_de = {e["id"]: (d, e["uv"]) for d, e in calcul.elements(plan)}
    debut = min((d for d, _ in uv_de.values()), default="9999")
    finies = examens.passes(conn, jour, {uv for _, uv in uv_de.values()}, debut)
    gardes = {i for i in calcul.uniques(plan) if uv_de[i][1] not in finies}
    for r in conn.execute(
        "SELECT r.tache_id, r.element FROM revisions_taches r JOIN taches t ON t.id = r.tache_id "
        "WHERE r.plan = ? AND t.statut IN ('todo', 'en_cours') "
        "AND substr(t.date_echeance, 1, 10) < ?",
        (nom, jour.isoformat()),
    ).fetchall():
        if r["element"] not in gardes:
            repo.annuler_tache(conn, r["tache_id"])


def seances_prevues(
    conn: sqlite3.Connection, jour: dt.date, plans_charges: dict[str, dict] | None = None
) -> list[dict]:
    """Éléments prévus le `jour` (à venir), d'après ce qui est fait jusqu'à la veille."""
    prevues = []
    for nom, plan in (plans() if plans_charges is None else plans_charges).items():
        faits = bilan(conn, nom, plan, jour - dt.timedelta(days=1)).faits
        dates = examens.dates(conn, jour, set(calcul.prevu(plan)))
        prevues += calcul.projeter(plan, faits, jour, dates).jours.get(jour.isoformat(), [])
    return prevues


def creer_taches_du_jour(
    conn: sqlite3.Connection, jour: dt.date, plans_charges: dict[str, dict] | None = None
) -> int:
    """Retire les séances ratées et crée celles de `jour`, recalculées, pour chaque plan (une seule
    fois par jour). Renvoie le nombre de séances créées."""
    creees = 0
    iso = jour.isoformat()
    for nom, plan in (plans() if plans_charges is None else plans_charges).items():
        _retirer_ratees(conn, nom, plan, jour)
        if conn.execute(
            "SELECT 1 FROM revisions_taches WHERE plan = ? AND jour = ? LIMIT 1", (nom, iso)
        ).fetchone():
            continue
        for element in seances_prevues(conn, jour, {nom: plan}):
            if conn.execute(
                "SELECT 1 FROM revisions_taches WHERE plan = ? AND element = ?",
                (nom, element["id"]),
            ).fetchone():
                continue
            tid = repo.inserer_tache(conn, None, titre_seance(element), 2, iso)
            conn.execute(
                "INSERT INTO revisions_taches (plan, element, tache_id, jour, uv, minutes) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (nom, element["id"], tid, iso, element["uv"], calcul.minutes(element)),
            )
            creees += 1
    return creees


def ouvertes(conn: sqlite3.Connection, jour: dt.date) -> list[str]:
    """Titres des séances de `jour` pas encore cochées."""
    return [
        r["titre"]
        for r in conn.execute(
            "SELECT t.titre FROM revisions_taches r JOIN taches t ON t.id = r.tache_id "
            "WHERE r.jour = ? AND t.statut IN ('todo', 'en_cours') ORDER BY t.id",
            (jour.isoformat(),),
        )
    ]


def seances_de_la_semaine(conn: sqlite3.Connection, jour: dt.date) -> str | None:
    """Séances de révision des 7 jours avant `jour` : faites, prévues et UV les plus manquées. C'est
    là que les séances ratées ressortent, pas dans les tâches. None si rien n'a été manqué."""
    lignes = conn.execute(
        "SELECT r.uv, sum(t.statut = 'fait') AS faites, count(*) AS prevues FROM revisions_taches r "
        "JOIN taches t ON t.id = r.tache_id WHERE r.jour >= ? AND r.jour < ? AND r.uv IS NOT NULL "
        "GROUP BY r.uv ORDER BY count(*) - sum(t.statut = 'fait') DESC, r.uv",
        ((jour - dt.timedelta(days=7)).isoformat(), jour.isoformat()),
    ).fetchall()
    faites, prevues = sum(r["faites"] for r in lignes), sum(r["prevues"] for r in lignes)
    if faites == prevues:
        return None
    pires = [
        f"{r['uv']} ({r['prevues'] - r['faites']})" for r in lignes if r["prevues"] > r["faites"]
    ]
    return (
        f"Révisions des 7 derniers jours : {faites} séance{'s' if faites > 1 else ''} "
        f"sur {prevues}. Surtout manquées : {', '.join(pires[:2])}."
    )


def resume(
    conn: sqlite3.Connection, jour: dt.date, plans_charges: dict[str, dict] | None = None
) -> list[dict]:
    """Chaque plan pour la page École et pour Claude : lien (`source`, https seulement), temps fait
    et prévu par UV, séances du jour, prochains jours, ce qui ne rentre plus, jours à préciser.

    Pour la suite, les séances du jour encore ouvertes sont comptées comme faites."""
    resumes = []
    iso = jour.isoformat()
    for nom, plan in (plans() if plans_charges is None else plans_charges).items():
        b = bilan(conn, nom, plan, jour)
        lignes = conn.execute(
            "SELECT t.titre, t.statut, r.uv, r.minutes FROM revisions_taches r "
            "JOIN taches t ON t.id = r.tache_id "
            "WHERE r.plan = ? AND r.jour = ? AND t.statut != 'annule' ORDER BY t.id",
            (nom, iso),
        ).fetchall()
        espere = dict(b.faits)
        for r in lignes:
            if r["statut"] != "fait" and (r["minutes"] or 0) > calcul.COURT:
                espere[r["uv"]] = espere.get(r["uv"], 0) + r["minutes"]
        creees = conn.execute(
            "SELECT 1 FROM revisions_taches WHERE plan = ? AND jour = ? LIMIT 1", (nom, iso)
        ).fetchone()
        prevu = calcul.prevu(plan)
        dates = examens.dates(conn, jour, set(prevu))
        lendemain = jour + dt.timedelta(days=1)
        suite = calcul.projeter(plan, espere, lendemain if creees else jour, dates)
        a_jour = calcul.projeter(plan, b.faits, jour).a_jour
        source = plan.get("source") or ""
        resumes.append(
            {
                "plan": nom,
                "nom": plan.get("nom") or nom,
                "source": source if source.startswith("https://") else None,
                "fin": max((d for d, _ in calcul.elements(plan)), default=None),
                "a_jour": a_jour,
                "uvs": [
                    {"uv": uv, "faites_min": b.faits.get(uv, 0), "prevues_min": m}
                    for uv, m in sorted(prevu.items(), key=lambda x: (-x[1], x[0]))
                ],
                "aujourdhui": [{"titre": r["titre"], "fait": r["statut"] == "fait"} for r in lignes]
                if creees
                else [{"titre": titre_seance(e), "fait": False} for e in suite.jours.get(iso, [])],
                "prochains": [
                    {"date": d, "seances": [titre_seance(e) for e in elements]}
                    for d, elements in sorted(suite.jours.items())
                    if d > iso
                ][:JOURS_MONTRES],
                "laisse": [
                    {"uv": uv, "minutes": m}
                    for uv, m in sorted(suite.laisse.items(), key=lambda x: (-x[1], x[0]))
                ],
                "a_preciser": b.a_preciser,
            }
        )
    return resumes


def pour_claude(conn: sqlite3.Connection, jour: dt.date) -> list[str]:
    """Lignes de <etat> : où en sont les révisions, et ce qui reste à demander à Tim."""
    lignes = []
    for r in resume(conn, jour):
        if not r["fin"] or r["fin"] < jour.isoformat():
            continue
        etat = "à jour" if r["a_jour"] else "en retard, plan redistribué chaque matin"
        lignes.append(f"Plan de révisions « {r['nom']} », jusqu'au {r['fin']} ({etat}) :")
        lignes.append(
            "- Fait / prévu : "
            + ", ".join(
                f"{u['uv']} {duree(u['faites_min'] / 60)} / {duree(u['prevues_min'] / 60)}"
                for u in r["uvs"]
            )
        )
        lignes += [
            f"- Prévu le {j['date']} : {' ; '.join(j['seances'])}" for j in r["prochains"][:3]
        ]
        if r["laisse"]:
            lignes.append(
                "- Ne rentre plus avant la fin : "
                + ", ".join(f"{x['uv']} {duree(x['minutes'] / 60)}" for x in r["laisse"])
            )
        lignes += [
            f"- Le {q['date']}, {duree(q['minutes'] / 60)} de chrono École sans UV connue : "
            "demande-lui laquelle."
            for q in r["a_preciser"]
        ]
    return lignes
