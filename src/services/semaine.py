"""Méthode de la semaine : mode P.A.C.E., 3 priorités, revue du dimanche, sessions Pilotest.

- La semaine va du lundi au dimanche (pas de fenêtre glissante) : on la juge sur ce qui a été
  fait depuis lundi.
- Le mode se choisit le dimanche, pendant la revue, pour la semaine qui suit ; il peut baisser en
  cours de semaine. Une semaine sans choix reprend le mode de la précédente (Nominal au début).
- Les compteurs viennent de ce qui est déjà saisi : sommeil du journal, séances de sport hors
  kiné, chrono domaine École (révision) et Projet perso, sessions Pilotest.
"""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.repositories import semaine as repo

# Cibles par semaine. None : pas de chiffre (le texte dit quoi faire).
MODES: dict[str, dict] = {
    "nominal": {
        "libelle": "Nominal",
        "quand": "Semaine calme",
        "cibles": {"sommeil": 480, "seances": 5, "pilotest": 2, "revision": 420, "projets": None},
        "textes": {
            "revision": "1 h par jour",
            "projets": "Oui, le soir",
            "seances": "2 piscine, 3 muscu",
        },
    },
    "plan_b": {
        "libelle": "Plan B",
        "quand": "Semaine chargée : rendu, partiel, rush au travail",
        "cibles": {"sommeil": 480, "seances": 3, "pilotest": 2, "revision": 420, "projets": None},
        "textes": {"revision": "1 h par jour", "projets": "1 créneau"},
    },
    "degrade": {
        "libelle": "Dégradé",
        "quand": "Examens ou grosse crise au travail",
        "cibles": {"sommeil": 480, "seances": 2, "pilotest": 1, "revision": None, "projets": None},
        "textes": {"revision": "Au maximum, avant 20 h 30", "projets": "Pause"},
    },
    "survie": {
        "libelle": "Survie",
        "quand": "Malade, coup dur",
        "cibles": {
            "sommeil": 480,
            "seances": None,
            "pilotest": None,
            "revision": None,
            "projets": None,
        },
        "textes": {
            "sommeil": "8 h et du repos",
            "seances": "Marche, étirements",
            "pilotest": "Pause",
            "revision": "Le strict minimum",
            "projets": "Pause",
        },
    },
}
COMPTEURS = (
    ("sommeil", "Sommeil moyen", "min"),
    ("seances", "Séances de sport", "séances"),
    ("pilotest", "Sessions Pilotest", "sessions"),
    ("revision", "Révision", "min"),
    ("projets", "Projets perso", "min"),
)


class SaisieInvalide(ValueError):
    """Message montré à l'utilisateur (422)."""


PREMIERE_REVUE_LONGUE = dt.date(2026, 12, 21)  # lundi de la semaine qu'elle prépare


def lundi(jour: dt.date) -> dt.date:
    return jour - dt.timedelta(days=jour.weekday())


def lundi_valide(texte: str) -> str:
    try:
        d = dt.date.fromisoformat(texte)
    except ValueError as exc:
        raise SaisieInvalide("Semaine invalide (AAAA-MM-JJ d'un lundi).") from exc
    if d.weekday() != 0:
        raise SaisieInvalide("La semaine se désigne par son lundi.")
    return d.isoformat()


def revue_longue(lundi_suivant: dt.date) -> bool:
    """Un dimanche sur deux, la revue dure 30 min. Compté en semaines depuis un lundi fixe, pas par
    le numéro de semaine : après une semaine 53 vient la 1, deux impaires de suite."""
    return (lundi_suivant - PREMIERE_REVUE_LONGUE).days // 7 % 2 == 0


def _cible_texte(code: str, cible: float | None, textes: dict) -> str:
    if code in textes and (cible is None or code == "seances"):
        return textes[code] if cible is None else f"{int(cible)} ({textes[code]})"
    if cible is None:
        return "—"
    if code in ("sommeil", "revision"):
        return f"{int(cible // 60)} h"
    return str(int(cible))


def compteurs(mode: str, valeurs: dict) -> list[dict]:
    """Compteurs de la semaine face aux cibles du mode (calcul pur, testé sans base)."""
    m = MODES[mode]
    out = []
    for code, libelle, unite in COMPTEURS:
        cible = m["cibles"][code]
        valeur = valeurs.get(code)
        out.append(
            {
                "code": code,
                "libelle": libelle,
                "unite": unite,
                "valeur": None if valeur is None else round(valeur, 1),
                "cible": cible,
                "cible_texte": _cible_texte(code, cible, m["textes"]),
                "atteint": cible is not None and valeur is not None and valeur >= cible,
            }
        )
    return out


def _semaine(conn, debut: dt.date) -> dict:
    """Ligne de la semaine, ou valeurs par défaut reprenant le mode de la précédente."""
    ligne = repo.semaine(conn, debut.isoformat())
    if ligne:
        return ligne
    avant = repo.derniere_avant(conn, debut.isoformat())
    return {
        "semaine": debut.isoformat(),
        "mode": avant["mode"] if avant else "nominal",
        "revue_le": None,
    }


def mode_de(conn, debut: dt.date) -> str:
    """Mode P.A.C.E. de la semaine du lundi `debut`."""
    return _semaine(conn, debut)["mode"]


def _priorites(ligne: dict) -> list[dict]:
    return [
        {"texte": ligne.get(f"priorite_{i}") or "", "fait": bool(ligne.get(f"fait_{i}"))}
        for i in (1, 2, 3)
    ]


def etat(jour: dt.date) -> dict:
    """Semaine en cours (mode, priorités, compteurs depuis lundi) et revue du dimanche.

    La revue prépare la semaine qui suit quand on est dimanche ; oubliée, elle se rattrape le
    lundi pour la semaine qui commence. Son bilan porte sur la semaine d'avant.
    """
    debut = lundi(jour)
    cible = debut + dt.timedelta(days=7) if jour.weekday() == 6 else debut
    passee = cible - dt.timedelta(days=7)
    fin_passee = min(passee + dt.timedelta(days=6), jour)
    with db_session() as conn:
        ligne = _semaine(conn, debut)
        prochaine = _semaine(conn, cible)
        avant = _semaine(conn, passee)
        valeurs = repo.compteurs(conn, debut.isoformat(), jour.isoformat())
        bilan = repo.compteurs(conn, passee.isoformat(), fin_passee.isoformat())
    return {
        "semaine": debut.isoformat(),
        "mode": ligne["mode"],
        "modes": [
            {"code": c, "libelle": m["libelle"], "quand": m["quand"], "cibles": compteurs(c, {})}
            for c, m in MODES.items()
        ],
        "priorites": _priorites(ligne),
        "compteurs": compteurs(ligne["mode"], valeurs),
        "revue": {
            "semaine": cible.isoformat(),
            "mode": prochaine["mode"],
            "priorites": _priorites(prochaine),
            "faite": prochaine.get("revue_le") is not None,
            "due": jour.weekday() in (6, 0) and prochaine.get("revue_le") is None,
            "longue": revue_longue(cible),
            "bilan": {
                "semaine": passee.isoformat(),
                "mode": avant["mode"],
                "priorites": _priorites(avant),
                "compteurs": compteurs(avant["mode"], bilan),
            },
        },
    }


def modifier(
    semaine: str,
    mode: str | None = None,
    priorites: list[str | None] | None = None,
    faits: list[bool] | None = None,
) -> None:
    """Change le mode, le texte des priorités ou leurs cases. Les champs absents ne bougent pas."""
    lundi_ = lundi_valide(semaine)
    valeurs: dict = {}
    if mode is not None:
        if mode not in MODES:
            raise SaisieInvalide(f"Mode inconnu : {mode!r}.")
        valeurs["mode"] = mode
    for nom, liste in (("priorite", priorites), ("fait", faits)):
        if liste is None:
            continue
        if len(liste) != 3:
            raise SaisieInvalide("Trois priorités, ni plus ni moins.")
        for i, v in enumerate(liste, 1):
            valeurs[f"{nom}_{i}"] = (
                ((v or "").strip()[:200] or None) if nom == "priorite" else int(bool(v))
            )
    with db_session() as conn:
        if mode is None and repo.semaine(conn, lundi_) is None:
            # Première écriture de la semaine : on fige le mode repris de la précédente.
            valeurs["mode"] = _semaine(conn, dt.date.fromisoformat(lundi_))["mode"]
        repo.enregistrer(conn, lundi_, valeurs)


def terminer_revue(semaine: str, maintenant: dt.datetime) -> None:
    lundi_ = lundi_valide(semaine)
    with db_session() as conn:
        mode = _semaine(conn, dt.date.fromisoformat(lundi_))["mode"]
        repo.enregistrer(
            conn, lundi_, {"mode": mode, "revue_le": maintenant.isoformat(timespec="minutes")}
        )


# ─── Pilotest ────────────────────────────────────────────────────────


def pilotest() -> dict:
    """Dernières sessions (récentes d'abord) et série des scores dans l'ordre du temps."""
    with db_session() as conn:
        sessions = repo.sessions_pilotest(conn)
    scores = [
        {"date": s["date"], "score": s["score"]}
        for s in reversed(sessions)
        if s["score"] is not None
    ]
    return {"sessions": sessions, "scores": scores}


def ajouter_pilotest(
    date: str, duree_min: int | None, score: float | None, notes: str | None
) -> None:
    try:
        jour = dt.date.fromisoformat(date).isoformat()
    except ValueError as exc:
        raise SaisieInvalide("Date invalide (AAAA-MM-JJ).") from exc
    if score is not None and not 0 <= score <= 100:
        raise SaisieInvalide("Le score va de 0 à 100.")
    if duree_min is not None and not 1 <= duree_min <= 600:
        raise SaisieInvalide("Durée : entre 1 et 600 minutes.")
    with db_session() as conn:
        repo.ajouter_pilotest(conn, jour, duree_min, score, (notes or "").strip() or None)


def supprimer_pilotest(session_id: int) -> bool:
    with db_session() as conn:
        return repo.supprimer_pilotest(conn, session_id)
