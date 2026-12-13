"""Mesures automatiques des objectifs et tendances des cartes de l'accueil.

Un objectif « mesuré » n'a pas de tâches : son avancement vient de ce qui est déjà saisi
(séances du journal, sommeil, concentration, temps d'écran). Rien n'est stocké en double :
tout est recalculé à la lecture, sur une fenêtre glissante de 7 jours.

Conventions de calcul (à garder identiques partout, cartes et page Objectifs) :
- séances par semaine = nombre de séances hors kiné sur les 7 derniers jours ;
- sommeil, concentration, écran = moyenne **des jours renseignés** sur 7 jours (un jour
  sans saisie n'est pas compté comme 0 h de sommeil ni comme 0 min d'écran), sauf la
  concentration, où un jour sans saisie compte 0 : ne pas travailler est une information ;
- « au moins » (sens min) : avancement = valeur / cible, plafonné à 100 % ;
- « au plus » (sens max, l'écran) : 100 % tant que la valeur reste sous la cible, sinon
  cible / valeur (4 h visées, 5 h faites → 80 %).
"""

from __future__ import annotations

import datetime as dt

from src.services import journal as journal_svc

MESURES: dict[str, dict] = {
    "seances_semaine": {
        "libelle": "Séances de sport par semaine",
        "unite": "séances",
        "sens": "min",
        "defaut": 3,
    },
    "sommeil_nuit": {
        "libelle": "Sommeil par nuit",
        "unite": "min",
        "sens": "min",
        "defaut": 450,
    },
    "concentration_jour": {
        "libelle": "Concentration par jour",
        "unite": "min",
        "sens": "min",
        "defaut": 360,
    },
    "ecran_jour": {
        "libelle": "Temps d'écran par jour (au plus)",
        "unite": "min",
        "sens": "max",
        "defaut": 240,
    },
}
JOURS_SERIE = 14


def series(jour: dt.date, jours: int = JOURS_SERIE + 6) -> dict[str, dict[str, float | None]]:
    """Valeurs brutes par jour (clé AAAA-MM-JJ) sur `jours` jours se terminant à `jour`."""
    debut = jour - dt.timedelta(days=jours - 1)
    entrees = {e["date_entry"]: e for e in journal_svc.historique(jours, jour)}
    out: dict[str, dict[str, float | None]] = {}
    for i in range(jours):
        d = (debut + dt.timedelta(days=i)).isoformat()
        e = entrees.get(d) or {}
        out[d] = {
            "seances": sum(1 for s in e.get("seances", []) if s["categorie"] != journal_svc.KINE),
            "sommeil": e.get("sommeil_min"),
            "concentration": e.get("focus_min"),
            "ecran": e.get("ecran_min"),
        }
    return out


def _valeur(code: str, jours7: list[dict]) -> float | None:
    """Valeur sur une fenêtre de 7 jours selon les conventions du module."""
    if code == "seances_semaine":
        return float(sum(j["seances"] for j in jours7))
    if code == "concentration_jour":
        return sum(j["concentration"] or 0 for j in jours7) / len(jours7)
    cle = {"sommeil_nuit": "sommeil", "ecran_jour": "ecran"}[code]
    connues = [j[cle] for j in jours7 if j[cle] is not None]
    return sum(connues) / len(connues) if connues else None


def avancement(code: str, valeur: float | None, cible: float) -> float:
    """Part de l'objectif atteinte (0 à 1), selon le sens de la mesure."""
    if valeur is None or cible <= 0:
        return 0.0
    if MESURES[code]["sens"] == "max":
        return 1.0 if valeur <= cible else round(cible / valeur, 3)
    return round(min(valeur / cible, 1.0), 3)


def mesurer(code: str, cible: float, jour: dt.date, donnees: dict | None = None) -> dict:
    """Valeur actuelle (7 derniers jours), avancement et série quotidienne glissante (14 jours).

    Chaque point de la série est la valeur de la fenêtre de 7 jours qui se termine ce jour-là :
    la courbe montre donc une tendance lissée, pas des pics d'un jour.
    """
    donnees = donnees or series(jour)
    dates = sorted(donnees)
    serie = []
    for i in range(len(dates) - JOURS_SERIE, len(dates)):
        fenetre = [donnees[d] for d in dates[max(0, i - 6) : i + 1]]
        serie.append({"date": dates[i], "valeur": _valeur(code, fenetre)})
    valeur = serie[-1]["valeur"]
    return {
        "code": code,
        **{k: MESURES[code][k] for k in ("libelle", "unite", "sens")},
        "cible": cible,
        "valeur": None if valeur is None else round(valeur, 1),
        "avancement": avancement(code, valeur, cible),
        "serie": serie,
    }


# ─── Tendances des cartes de l'accueil ───────────────────────────────


def _duree(minutes: float) -> str:
    m = round(minutes)
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def _ecart(minutes: float) -> str:
    signe = "+" if minutes > 0 else "−"
    return f"{signe}{_duree(abs(minutes))}"


def concentration(jour: dt.date, donnees: dict | None = None) -> dict:
    """Concentration du jour, moyenne des 7 jours précédents et minutes des 14 derniers jours
    (aperçu de la carte). Jours sans saisie = 0."""
    donnees = donnees or series(jour, JOURS_SERIE)
    dates = sorted(donnees)
    aujourd_hui = donnees[dates[-1]]["concentration"] or 0
    avant = [donnees[d]["concentration"] or 0 for d in dates[-8:-1]]
    moyenne = sum(avant) / len(avant) if avant else 0
    return {
        "aujourdhui_min": aujourd_hui,
        "moyenne_7j_min": round(moyenne, 1),
        "ecart_min": round(aujourd_hui - moyenne, 1),
        "serie_14j": [donnees[d]["concentration"] or 0 for d in dates[-JOURS_SERIE:]],
    }


def _seances_par_categorie(entrees: list[dict]) -> tuple[dict[str, int], dict[str, int]]:
    minutes: dict[str, int] = {}
    nombre: dict[str, int] = {}
    for e in entrees:
        for s in e.get("seances", []):
            minutes[s["categorie"]] = minutes.get(s["categorie"], 0) + (s["duree_min"] or 0)
            nombre[s["categorie"]] = nombre.get(s["categorie"], 0) + 1
    return minutes, nombre


def tendances_sport(jour: dt.date) -> list[str]:
    """Phrases courtes sur le sport et le sommeil, de la plus parlante à la moins parlante.

    Comparaisons à période égale (cette semaine contre la précédente, 30 jours contre les 30
    d'avant). Une hausse en % n'est écrite que si la période précédente n'est pas vide, pour
    éviter les « +∞ % ».
    """
    h60 = journal_svc.historique(60, jour)
    limite7 = (jour - dt.timedelta(days=6)).isoformat()
    limite14 = (jour - dt.timedelta(days=13)).isoformat()
    limite30 = (jour - dt.timedelta(days=29)).isoformat()
    semaine = [e for e in h60 if e["date_entry"] >= limite7]
    precedente = [e for e in h60 if limite14 <= e["date_entry"] < limite7]
    mois = [e for e in h60 if e["date_entry"] >= limite30]
    kine = journal_svc.KINE
    min7, nb7 = _seances_par_categorie(semaine)
    minp, nbp = _seances_par_categorie(precedente)
    min30, _ = _seances_par_categorie(mois)
    phrases = []
    total7 = sum(v for k, v in min7.items() if k != kine)
    totalp = sum(v for k, v in minp.items() if k != kine)
    if total7 or totalp:
        texte = f"{_duree(total7)} de sport cette semaine"
        if totalp or total7:
            texte += (
                f" ({_ecart(total7 - totalp)} par rapport à la semaine dernière)"
                if total7 != totalp
                else " (comme la semaine dernière)"
            )
        phrases.append(texte)
    for cat in sorted(nb7, key=lambda c: -nb7[c]):
        if cat == kine or not nbp.get(cat):
            continue
        variation = round(100 * (nb7[cat] - nbp[cat]) / nbp[cat])
        if variation:
            phrases.append(
                f"{'+' if variation > 0 else '−'}{abs(variation)} % de séances « {cat} » cette semaine"
            )
    for cat, minutes in sorted(min30.items(), key=lambda kv: -kv[1])[:2]:
        if cat != kine and minutes:
            phrases.append(f"{_duree(minutes)} de « {cat} » sur 30 jours")
    som7 = [e["sommeil_min"] for e in semaine if e.get("sommeil_min")]
    somp = [e["sommeil_min"] for e in precedente if e.get("sommeil_min")]
    if som7:
        moy = sum(som7) / len(som7)
        texte = f"Sommeil moyen : {_duree(moy)} par nuit cette semaine"
        if somp:
            texte += f" ({_ecart(moy - sum(somp) / len(somp))})"
        phrases.append(texte)
    return phrases or [
        "Pas encore de séance ni de nuit notée : ajoute-les dans Sport ou dans le journal."
    ]
