"""Tendances de Tim face à ses cibles (mode P.A.C.E. et plan de révisions) : calculs, sans IA.

Chaque semaine compare ce qui est fait à la cible du mode choisi. Sur les 4 dernières semaines
entières, Jarvis en tire des constats (« en baisse », « sous la cible ») et une correction, une seule :
celle de la cible la moins bien tenue. Affiché dans le Bilan, donné à Claude, envoyé le dimanche.
"""

from __future__ import annotations

import datetime as dt
import sqlite3

from src.repositories import semaine as semaine_repo
from src.services import habitudes, plan_revisions, revisions, semaine

SEMAINES = 4
VARIATION = 0.2  # en dessous de 20 % d'une semaine à l'autre, pas une tendance

Bilan = dict[str, tuple[float, float]]  # compteur → (fait, cible)

NOMS = {
    "revision": "Concentration sur les cours",
    "seances": "Sport",
    "pilotest": "Pilotest",
    "sommeil": "Sommeil",
}


def _revision(conn: sqlite3.Connection, lundi: dt.date, jour: dt.date) -> tuple[int, int]:
    """(minutes prévues cette semaine par les plans de révisions, minutes faites depuis lundi)."""
    prevues = faites = 0
    a, b = lundi.isoformat(), (lundi + dt.timedelta(days=6)).isoformat()
    for nom, plan in revisions.plans().items():
        prevues += sum(
            plan_revisions.minutes(e) for d, e in plan_revisions.seances(plan) if a <= d <= b
        )
        avant = revisions.bilan(conn, nom, plan, lundi - dt.timedelta(days=1)).faits
        faites += sum(revisions.bilan(conn, nom, plan, jour).faits.values()) - sum(avant.values())
    return prevues, faites


def bilan_semaine(conn: sqlite3.Connection, jour: dt.date) -> Bilan:
    """Fait et cible de chaque compteur, du lundi à `jour`. La cible vient du mode P.A.C.E., sauf la
    révision quand un plan de révisions couvre la semaine. Sommeil absent si aucune nuit notée."""
    lundi = semaine.lundi(jour)
    valeurs = semaine_repo.compteurs(conn, lundi.isoformat(), jour.isoformat())
    cibles = dict(semaine.MODES[semaine.mode_de(conn, lundi)]["cibles"])
    prevues, faites = _revision(conn, lundi, jour)
    if prevues:
        cibles["revision"] = prevues
    valeurs["revision"] = max(valeurs["revision"], faites)
    return {c: (valeurs[c], cibles[c]) for c in NOMS if cibles[c] and valeurs[c] is not None}


def en_clair(code: str, n: float) -> str:
    if code in ("revision", "sommeil"):
        return revisions.duree(n / 60)
    nom = "séance" if code == "seances" else "session"
    return f"{int(n)} {nom}{'s' if n > 1 else ''}"


def constats(passees: list[Bilan]) -> list[str]:
    """Phrases sur les semaines entières, de la plus ancienne à la plus récente (3 au moins)."""
    out = []
    for code, nom in NOMS.items():
        suite = [b[code] for b in passees if code in b]
        if len(suite) < 3:
            continue
        a, b, c = (fait for fait, _ in suite[-3:])
        chemin = " → ".join(en_clair(code, x) for x in (a, b, c))
        sous = sum(1 for fait, cible in suite if fait < cible)
        if b < a * (1 - VARIATION) and c < b * (1 - VARIATION):
            out.append(f"{nom} en baisse deux semaines de suite : {chemin}.")
        elif a and b > a * (1 + VARIATION) and c > b * (1 + VARIATION):
            out.append(f"{nom} en hausse deux semaines de suite : {chemin}.")
        elif sous >= 3:
            out.append(f"{nom} sous la cible {sous} semaines sur {len(suite)}.")
    return out


def correction(bilan: Bilan) -> str | None:
    """Une seule chose à changer : la cible la moins bien tenue, avec un geste précis."""
    ratees = {c: fait / cible for c, (fait, cible) in bilan.items() if fait < cible}
    if not ratees:
        return None
    code = min(ratees, key=lambda c: (ratees[c], list(NOMS).index(c)))
    fait, cible = bilan[code]
    if code == "revision":
        par_jour = -(-int(cible) // 6 // 15) * 15 or 15
        return f"À corriger d'abord : les cours, {revisions.duree(par_jour / 60)} par jour, 6 jours sur 7."
    if code == "sommeil":
        return f"À corriger d'abord : le sommeil, au lit {round(cible - fait)} min plus tôt."
    if code == "seances":
        return f"À corriger d'abord : le sport, pose tes {int(cible)} séances dans le Calendrier dès lundi."
    return f"À corriger d'abord : Pilotest, {en_clair(code, cible)} dans la semaine, sur une pause de midi."


def analyse(conn: sqlite3.Connection, jour: dt.date) -> dict:
    """Semaine en cours et 4 dernières semaines entières, constats, correction, habitudes et règles
    proposées. Les séances de révision ratées ressortent dans les constats. Une semaine où rien n'est noté est `vide` et ne compte pas."""
    lundi = semaine.lundi(jour)
    lignes = []
    for i in range(SEMAINES, -1, -1):
        debut = lundi - dt.timedelta(weeks=i)
        b = bilan_semaine(conn, min(debut + dt.timedelta(days=6), jour))
        lignes.append((debut, b, not any(fait for fait, _ in b.values())))
    passees = [b for _, b, vide in lignes[:-1] if not vide]
    if jour.weekday() == 6 and not lignes[-1][2]:  # dimanche : la semaine est finie
        passees.append(lignes[-1][1])
    comptes = habitudes.sessions_tenues(conn, jour)
    return {
        "semaines": [
            {
                "semaine": d.isoformat(),
                "vide": vide,
                "compteurs": [
                    {
                        "code": c,
                        "nom": NOMS[c],
                        "fait": en_clair(c, fait),
                        "cible": en_clair(c, cible),
                        "atteint": fait >= cible,
                    }
                    for c, (fait, cible) in b.items()
                ],
            }
            for d, b, vide in lignes
        ],
        "constats": [c for c in (revisions.seances_de_la_semaine(conn, jour),) if c]
        + constats(passees),
        "correction": correction(passees[-1]) if passees else None,
        "habitudes": habitudes.phrases(comptes),
        "proposees": habitudes.proposees(conn),
    }


def en_texte(conn: sqlite3.Connection, jour: dt.date) -> list[str]:
    """Lignes pour Claude (discussion et résumé de la semaine)."""
    a = analyse(conn, jour)
    lignes = [
        f"- Semaine du {s['semaine']} : "
        + ", ".join(f"{c['nom']} {c['fait']} sur {c['cible']}" for c in s["compteurs"])
        for s in a["semaines"]
        if not s["vide"]
    ]
    lignes += [f"- {p}" for p in [*a["constats"], *a["habitudes"], a["correction"]] if p]
    lignes += [
        f"- Règle proposée #{p['id']}, en attente de sa réponse : {p['regle']} ({p['raison']})"
        for p in a["proposees"]
    ]
    return ["Cibles et tendances (calculées par Jarvis) :", *lignes] if lignes else []


def message_du_dimanche(conn: sqlite3.Connection, jour: dt.date) -> tuple[str, str] | None:
    b = bilan_semaine(conn, jour)
    if not any(fait for fait, _ in b.values()):
        return None
    tenues = sum(1 for fait, cible in b.values() if fait >= cible)
    titre = f"Ta semaine : {tenues} cible{'s' if tenues > 1 else ''} sur {len(b)} tenue{'s' if tenues > 1 else ''}"
    texte = [*analyse(conn, jour)["constats"][:2], correction(b) or "Tout est tenu, continue."]
    return titre, " ".join(texte)
