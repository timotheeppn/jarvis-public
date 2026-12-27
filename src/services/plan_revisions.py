"""Recalcul d'un plan de révisions d'après ce qui a été fait. Calculs purs, sans base.

Le plan (fichier JSON, voir `revisions.py`) donne les créneaux : combien de séances chaque jour, de
quelle durée, et les jours de repos. Tant que Tim est à jour, il est suivi tel quel. Dès qu'une
séance manque, les créneaux restants sont redistribués, sans en ajouter :

- l'UV choisie est celle dont la part faite, une fois cette séance comptée, serait la plus faible
  (temps ÷ temps prévu). Celles qui ont le plus d'heures prévues, donc les plus en danger, passent
  d'abord ; une UV facile n'a une séance que s'il reste assez de place ;
- une UV n'a plus de séance après son examen (`examens.py`) ou, s'il n'est pas connu, après sa
  dernière date dans le plan d'origine. Le jour de l'examen, seulement si le plan le prévoyait ;
- une séance prévue le jour même de l'examen de son UV (« relire les fiches ») reste telle quelle.
  Les derniers créneaux servent donc aux UV dont l'examen est le plus tard, et les premiers sont
  partagés en tenant compte de ce que ces UV auront plus tard (`_parts`) ;
- le contenu est celui que le plan prévoit pour cette UV à cette date (fiche, exercices, annale) ;
  une UV jamais travaillée commence par sa première étape ;
- ce qui ne rentre plus est compté dans `laisse`.

Les éléments de 30 min au plus ne sont pas redistribués : répétés (15 min d'anglais par jour), ils
restent à leur jour et ne se rattrapent pas ; uniques (« récupérer les annales »), ils restent
ouverts jusqu'à être cochés.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter, defaultdict
from dataclasses import dataclass

COURT = 30  # minutes : au-delà, l'élément est une séance
FOIS_ROUTINE = 3


@dataclass(frozen=True)
class Projection:
    jours: dict[str, list[dict]]  # date → éléments {id, uv, titre, heures}
    a_jour: bool
    laisse: dict[str, int]  # UV → minutes du plan qui ne rentrent plus


def minutes(element: dict) -> int:
    return round(element["heures"] * 60)


def elements(plan: dict) -> list[tuple[str, dict]]:
    """(date, élément) dans l'ordre des dates."""
    return sorted(
        (
            (j["date"], e)
            for j in plan.get("jours", [])
            if j.get("date")
            for e in j.get("taches", [])
        ),
        key=lambda x: x[0],
    )


def seances(plan: dict) -> list[tuple[str, dict]]:
    return [(d, e) for d, e in elements(plan) if minutes(e) > COURT]


def uniques(plan: dict) -> set[str]:
    """Id des éléments courts à faire une fois : ils restent ouverts tant qu'ils ne sont pas faits."""
    courts = [e for _, e in elements(plan) if minutes(e) <= COURT]
    fois = Counter((e["uv"], e["titre"]) for e in courts)
    return {e["id"] for e in courts if fois[e["uv"], e["titre"]] < FOIS_ROUTINE}


def prevu(plan: dict, avant: str | None = None) -> dict[str, int]:
    """Minutes de séances prévues par UV, en tout ou avant une date."""
    total: dict[str, int] = defaultdict(int)
    for d, e in seances(plan):
        total[e["uv"]] += minutes(e) if avant is None or d < avant else 0
    return dict(total)


def _parts(
    creneaux: list[tuple[str, dict]],
    fait: dict[str, int],
    total: dict[str, int],
    limites: dict[str, str],
) -> Counter:
    """Nombre de créneaux par UV. On part du dernier : après un examen, seules les UV suivantes
    peuvent servir, et ce qu'elles y gagnent laisse la place aux autres avant."""
    fait, parts = dict(fait), Counter()
    for d, e in reversed(creneaux):
        if possibles := [uv for uv in total if fait[uv] < total[uv] and d <= limites[uv]]:
            uv = _moins_avancee(possibles, fait, total, minutes(e))
            parts[uv] += 1
            fait[uv] += minutes(e)
    return parts


def _moins_avancee(uvs: list[str], fait: dict[str, int], total: dict[str, int], duree: int) -> str:
    return min(uvs, key=lambda u: ((fait[u] + duree) / total[u], -total[u], u))


def _tient(parts: Counter, dates: list[str], limites: dict[str, str]) -> bool:
    """Les créneaux restants (`dates`) suffisent-ils à placer chaque part avant sa limite ?"""
    return all(
        sum(n for uv, n in parts.items() if limites[uv] <= limite)
        <= sum(1 for d in dates if d <= limite)
        for limite in set(limites.values())
    )


def _limite(derniere: str, examen: str | None) -> str:
    """Dernier jour où une UV peut avoir une séance."""
    if examen is None:
        return derniere
    veille = (dt.date.fromisoformat(examen) - dt.timedelta(days=1)).isoformat()
    return max(min(derniere, examen), veille)


def projeter(
    plan: dict, faits: dict[str, int], debut: dt.date, examens: dict[str, str] | None = None
) -> Projection:
    """Séances de `debut` à la fin du plan, d'après les minutes déjà faites par UV. `examens` : UV →
    date de l'examen, quand elle est connue."""
    iso = debut.isoformat()
    total = prevu(plan)
    a_jour = all(faits.get(uv, 0) >= m for uv, m in prevu(plan, iso).items())
    etapes: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for d, e in seances(plan):
        etapes[e["uv"]].append((d, e["titre"]))
    limites = {uv: _limite(e[-1][0], (examens or {}).get(uv)) for uv, e in etapes.items()}
    fait = {uv: faits.get(uv, 0) for uv in total}
    examens = examens or {}
    a_garder = [(d, e) for d, e in seances(plan) if d >= iso and examens.get(e["uv"]) == d]
    for _, e in a_garder if not a_jour else []:
        fait[e["uv"]] += minutes(e)
    creneaux = [(d, e) for d, e in seances(plan) if d >= iso and (d, e) not in a_garder]
    dates = [d for d, _ in creneaux]
    parts = Counter() if a_jour else _parts(creneaux, fait, total, limites)
    jours: dict[str, list[dict]] = defaultdict(list)
    for d, e in elements(plan):
        if d < iso:
            continue
        if a_jour or minutes(e) <= COURT:
            jours[d].append(e)
            if minutes(e) > COURT:
                fait[e["uv"]] += minutes(e)
            continue
        if (d, e) in a_garder:
            jours[d].append(e)
            continue
        dates.pop(0)
        ouvertes = [uv for uv in total if fait[uv] < total[uv] and d <= limites[uv]]
        # Une part en moins pour l'UV choisie ; sans part restante, elle ne prend qu'un créneau en trop
        possibles = [uv for uv in ouvertes if _tient(parts - Counter([uv]), dates, limites)]
        if not possibles:
            continue  # tout est couvert, ou les examens restants sont prêts : le créneau est libre
        uv = _moins_avancee(possibles, fait, total, minutes(e))
        parts -= Counter([uv])
        if fait[uv] == 0:
            titre = etapes[uv][0][1]
        else:
            titre = next((t for j, t in etapes[uv] if j >= d), etapes[uv][-1][1])
        numero = sum(1 for x in jours[d] if minutes(x) > COURT)
        jours[d].append({"id": f"{d}+{numero}", "uv": uv, "titre": titre, "heures": e["heures"]})
        fait[uv] += minutes(e)
        if fait[uv] >= total[uv]:
            del parts[uv]  # séances plus longues que prévu : ses parts en trop vont aux autres
    laisse = {} if a_jour else {uv: total[uv] - fait[uv] for uv in total if fait[uv] < total[uv]}
    return Projection(dict(jours), a_jour, laisse)
