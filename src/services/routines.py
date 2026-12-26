"""Routines : « chaque dimanche à 18 h, crée la tâche revue ». Ce que Jarvis fait seul, à une heure
et des jours choisis, une fois par jour au plus.

Une routine enchaîne 1 à 5 étapes, toutes déjà connues de Jarvis (aucune commande sur le PC) :
- `tache` : ajoute une tâche, pour le jour même ou dans N jours ;
- `rappel` : un rappel qui sonne à l'heure dans l'app Rappels (`src/services/rappels.py`) ;
- `replanifier` : refait le plan du jour, ou d'un jour suivant ;
- `demander` : pose une question à Claude et envoie sa réponse dans l'app Rappels. C'est la seule
  étape qui utilise l'IA, et Claude n'y fait aucune action.

Une condition facultative évite les rappels inutiles (« si je n'ai pas fait de sport »). Les règles
sont ici ; l'exécution et la tâche de fond dans `src/cerveau/automate.py`.
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import sqlite3

from src.cerveau.analyse import sans_accents
from src.jarvis import compagnon
from src.repositories import automatisations as depot
from src.repositories import journal as journal_repo

TABLE = "routines"
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
ETAPES = ("tache", "rappel", "replanifier", "demander")
CONDITIONS = {
    "pas_de_sport": "si aucune séance de sport n'est notée",
    "taches_en_retard": "s'il y a des tâches en retard",
}
NOM_MAX, TEXTE_MAX, ETAPES_MAX, ROUTINES_MAX = 80, 300, 5, 40


class RoutineInvalide(ValueError):
    """Saisie refusée ; le message est montré tel quel."""


class RoutineIntrouvable(RoutineInvalide):
    pass


# ── Lecture de ce qui est demandé ──────────────────────────────────────────────


def lire_jours(texte: str) -> tuple[str, int | None]:
    """« dimanche », « lundi, jeudi », « tous », « semaine », « weekend », « mois 1 » →
    (jours de la semaine en chiffres, jour du mois)."""
    t = sans_accents(texte).strip()
    if m := re.fullmatch(r"mois (\d{1,2})", t):
        if 1 <= int(m[1]) <= 31:
            return "", int(m[1])
        raise RoutineInvalide("Jour du mois : de 1 à 31.")
    groupes = {"tous": "0123456", "semaine": "01234", "weekend": "56"}
    if t in groupes:
        return groupes[t], None
    mots = [m for m in re.split(r"[\s,;]+|\bet\b", t) if m]
    try:
        chiffres = {str(JOURS.index(m)) for m in mots}
    except ValueError:
        chiffres = set()
    if not chiffres:
        raise RoutineInvalide("Jours attendus : « dimanche », « lundi, jeudi », « tous »…")
    return "".join(sorted(chiffres)), None


def lire_heure(texte: str) -> str:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", texte.strip())
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise RoutineInvalide("Heure attendue, par exemple 18:00.")
    return f"{int(m[1]):02d}:{m[2]}"


def lire_etapes(brutes: object) -> list[dict]:
    """Étapes vérifiées ; RoutineInvalide si une seule ne va pas (rien n'est sauté en silence)."""
    if not isinstance(brutes, list) or not brutes:
        raise RoutineInvalide("Dis ce que la routine doit faire.")
    if len(brutes) > ETAPES_MAX:
        raise RoutineInvalide(f"{ETAPES_MAX} étapes au plus.")
    propres = []
    for e in brutes:
        type_ = e.get("type") if isinstance(e, dict) else None
        if type_ not in ETAPES:
            raise RoutineInvalide("Étape inconnue (tâche, rappel, plan à refaire ou question).")
        texte = re.sub(r"\s+", " ", str(e.get("texte") or "")).strip()
        if not texte and type_ != "replanifier":
            raise RoutineInvalide("Une étape est vide.")
        if len(texte) > TEXTE_MAX:
            raise RoutineInvalide(f"Étape trop longue ({TEXTE_MAX} caractères au plus).")
        try:
            dans = int(e.get("dans_jours") or 0)
        except (TypeError, ValueError):
            dans = -1
        if not 0 <= dans <= 60:
            raise RoutineInvalide("Délai : de 0 à 60 jours.")
        propres.append({"type": type_, "texte": texte, "dans_jours": dans})
    return propres


# ── Écriture ───────────────────────────────────────────────────────────────────


def trouver(conn: sqlite3.Connection, routine_id: int) -> dict:
    r = depot.lire(conn, TABLE, routine_id)
    if r is None:
        raise RoutineIntrouvable("Routine introuvable.")
    return r


def _deja_passee(heure: str, maintenant: dt.datetime) -> str | None:
    """Une routine créée ou relancée après son heure attend la prochaine fois."""
    return maintenant.date().isoformat() if heure <= f"{maintenant:%H:%M}" else None


def enregistrer(
    conn: sqlite3.Connection, champs: dict, maintenant: dt.datetime, routine_id: int | None = None
) -> tuple[dict, str | None]:
    """Crée la routine, ou change celle de `routine_id` (ou du même nom). `champs` : nom, heure,
    jours, condition, etapes ; à la modification, un champ absent ou vide ne change pas. Renvoie
    la routine et ce qui a été fait : « créée », « modifiée » ou None."""
    nom = re.sub(r"\s+", " ", str(champs.get("nom") or "")).strip()
    if len(nom) > NOM_MAX:
        raise RoutineInvalide(f"Nom trop long ({NOM_MAX} caractères au plus).")
    propres: dict = {"nom": nom, "cle": sans_accents(nom)} if nom else {}
    if champs.get("heure"):
        propres["heure"] = lire_heure(champs["heure"])
    if champs.get("jours"):
        propres["jours"], propres["jour_mois"] = lire_jours(champs["jours"])
    if condition := champs.get("condition"):
        if condition not in (*CONDITIONS, "toujours"):
            raise RoutineInvalide("Condition inconnue.")
        propres["condition"] = None if condition == "toujours" else condition
    if champs.get("etapes"):
        propres["etapes"] = json.dumps(lire_etapes(champs["etapes"]), ensure_ascii=False)

    existante = (
        trouver(conn, routine_id)
        if routine_id
        else depot.par_cle(conn, TABLE, propres.get("cle", ""))
    )
    if existante is None:
        for cle, message in (
            ("nom", "Donne un nom à la routine."),
            ("heure", "À quelle heure ?"),
            ("jours", "Quels jours ?"),
            ("etapes", "Dis ce que la routine doit faire."),
        ):
            if cle not in propres:
                raise RoutineInvalide(message)
        if len(depot.liste(conn, TABLE)) >= ROUTINES_MAX:
            raise RoutineInvalide(f"{ROUTINES_MAX} routines au plus : supprimes-en une d'abord.")
        propres["cree_le"] = maintenant.date().isoformat()
        propres["derniere_le"] = _deja_passee(propres["heure"], maintenant)
        nouvel_id = depot.creer(conn, TABLE, propres)
        if nouvel_id is None:
            raise RoutineInvalide("Une routine de ce nom existe déjà.")
        return trouver(conn, nouvel_id), "créée"
    homonyme = depot.par_cle(conn, TABLE, propres["cle"]) if nom else None
    if homonyme and homonyme["id"] != existante["id"]:
        raise RoutineInvalide("Une routine de ce nom existe déjà.")
    changes = {k: v for k, v in propres.items() if v != existante[k]}
    if {"heure", "jours", "jour_mois"} & changes.keys():
        changes["derniere_le"] = _deja_passee(changes.get("heure", existante["heure"]), maintenant)
    depot.modifier(conn, TABLE, existante["id"], changes)
    return trouver(conn, existante["id"]), "modifiée" if changes else None


def activer(conn: sqlite3.Connection, routine_id: int, active: bool, maintenant: dt.datetime):
    r = trouver(conn, routine_id)
    if bool(r["active"]) != active:
        champs: dict = {"active": int(active)}
        if active and r["derniere_le"] != maintenant.date().isoformat():
            champs["derniere_le"] = _deja_passee(r["heure"], maintenant)
        depot.modifier(conn, TABLE, routine_id, champs)
    return r


def supprimer(conn: sqlite3.Connection, routine_id: int) -> dict:
    r = trouver(conn, routine_id)
    depot.supprimer(conn, TABLE, routine_id)
    return r


# ── Quand et quoi ──────────────────────────────────────────────────────────────


def due(r: dict, maintenant: dt.datetime) -> bool:
    """À lancer maintenant ? Le PC allumé après l'heure rattrape le jour même, pas la veille."""
    return a_venir(r, maintenant.date()) and f"{maintenant:%H:%M}" >= r["heure"]


def a_venir(r: dict, jour: dt.date) -> bool:
    """Prévue `jour` et pas encore passée ?"""
    if not r["active"] or r["derniere_le"] == jour.isoformat():
        return False
    if r["jour_mois"]:
        dernier = calendar.monthrange(jour.year, jour.month)[1]
        return jour.day == min(r["jour_mois"], dernier)
    return str(jour.weekday()) in r["jours"]


def condition_remplie(conn: sqlite3.Connection, condition: str | None, jour: dt.date) -> bool:
    d = jour.isoformat()
    if condition == "pas_de_sport":
        repos = (journal_repo.lire(conn, d) or {}).get(
            "sans_sport"
        )  # repos déclaré : pas de rappel
        seances = [s for s in journal_repo.seances(conn, d) if s["categorie"] != compagnon.KINE]
        return not repos and not seances
    if condition == "taches_en_retard":
        return bool(
            conn.execute(
                "SELECT 1 FROM taches WHERE statut IN ('todo', 'en_cours') "
                "AND substr(date_echeance, 1, 10) < ? LIMIT 1",
                (d,),
            ).fetchone()
        )
    return True


def quand(r: dict) -> str:
    """« chaque dimanche à 18:00, si … »."""
    if r["jour_mois"]:
        n = r["jour_mois"]
        jours = "le dernier jour du mois" if n == 31 else f"le {n}{'er' if n == 1 else ''} du mois"
    elif r["jours"] == "0123456":
        jours = "chaque jour"
    elif r["jours"] == "01234":
        jours = "du lundi au vendredi"
    else:
        noms = [JOURS[int(j)] for j in r["jours"]]
        jours = "chaque " + (", ".join(noms[:-1]) + " et " + noms[-1] if noms[1:] else noms[0])
    si = f", {CONDITIONS[r['condition']]}" if r["condition"] else ""
    return f"{jours} à {r['heure']}{si}"


def etape_en_clair(e: dict) -> str:
    n = e["dans_jours"]
    delai = f", {n} jour{'s' if n > 1 else ''} après" if n else ""
    if e["type"] == "tache":
        return f"ajouter la tâche « {e['texte']} »{delai}"
    if e["type"] == "rappel":
        return f"me rappeler « {e['texte']} »"
    if e["type"] == "replanifier":
        return f"refaire le plan du jour{delai}"
    return f"demander à Claude « {e['texte']} »"


def en_clair(r: dict) -> dict:
    """Routine prête à afficher (page Automatisations)."""
    return {
        **{c: r[c] for c in ("id", "nom", "derniere_le", "dernier_compte")},
        "active": bool(r["active"]),
        "quand": quand(r),
        "etapes": [etape_en_clair(e) for e in json.loads(r["etapes"])],
    }


def pour_claude(conn: sqlite3.Connection) -> list[str]:
    lignes = [
        f"- #{r['id']} {r['nom']} : {r['quand']} ; {' ; '.join(r['etapes'])}"
        f"{'' if r['active'] else ' (en pause)'}"
        for r in map(en_clair, depot.liste(conn, TABLE))
    ]
    return ["Routines (#id pour les modifier) :", *lignes] if lignes else []
