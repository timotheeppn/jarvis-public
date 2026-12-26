"""Emploi du temps de l'école : fichiers .ics exportés du calendrier de l'iPhone (ou de l'ENT).

Les fichiers sont dans le dossier `JARVIS_EDT` (par défaut `~/.config/jarvis/emploi-du-temps/`,
hors dépôt : c'est personnel). Le planificateur évite ces cours comme des rendez-vous.

Répétitions comprises : `RRULE:FREQ=WEEKLY` avec `BYDAY`, `INTERVAL`, `UNTIL` ou `COUNT`, et les
jours retirés par `EXDATE`. Une autre règle est ignorée (journalisée), l'événement compte alors une
seule fois. Pas de serveur ici : un emploi du temps change peu, on relit les fichiers à chaque plan.

Une séance déplacée, annulée ou changée de salle (par la discussion ou un mail) est notée dans la
table `cours_modifies`, appliquée à la lecture quand l'appelant passe sa connexion : les fichiers
ne sont jamais réécrits. Sans connexion, on lit les fichiers tels quels (les tests n'ouvrent
jamais la vraie base).
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import sqlite3
from pathlib import Path

from src.core.tz import tz
from src.repositories import cours_modifies as depot
from src.services.agenda import _deplier, _moment, _nom, _texte

log = logging.getLogger(__name__)

_JOURS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def dossier() -> Path:
    defaut = Path.home() / ".config" / "jarvis" / "emploi-du-temps"
    return Path(os.environ.get("JARVIS_EDT") or defaut)


def _regle(texte: str) -> dict[str, str]:
    return dict(p.split("=", 1) for p in texte.split(";") if "=" in p)


def _cours(ics: str) -> list[dict]:
    """Événements bruts : propriétés utiles, lignes EXDATE gardées à part."""
    cours, props, exdates, dedans = [], {}, [], False
    for ligne in _deplier(ics):
        haut = ligne.upper()
        if haut == "BEGIN:VEVENT":
            props, exdates, dedans = {}, [], True
        elif haut == "END:VEVENT" and dedans:
            dedans = False
            cours.append({**props, "EXDATE": exdates})
        elif dedans and ":" in ligne:
            nom = _nom(ligne)
            if nom == "EXDATE":
                exdates.append(ligne)
            else:
                props.setdefault(nom, ligne)
    return cours


def _a_lieu(c: dict, debut: dt.datetime, jour: dt.date, fuseau) -> bool:
    """Une occurrence de ce cours tombe-t-elle le `jour` ?"""
    if jour < debut.date():
        return False
    if "RRULE" not in c:
        return jour == debut.date()
    regle = _regle(c["RRULE"].split(":", 1)[1].strip())
    if regle.get("FREQ", "").upper() != "WEEKLY":
        log.info("Emploi du temps : règle non gérée (%s), cours compté une fois", regle)
        return jour == debut.date()
    jours = {
        _JOURS[j[-2:].upper()]
        for j in regle.get("BYDAY", "").split(",")
        if j[-2:].upper() in _JOURS
    }
    if jour.weekday() not in (jours or {debut.weekday()}):
        return False
    intervalle = max(int(regle.get("INTERVAL", "1") or 1), 1)
    # Semaines du lundi au dimanche (RFC 5545) : un cours du jeudi et du lundi, une semaine sur
    # deux, n'a pas lieu le lundi qui suit son premier jeudi.
    lundi_debut = debut.date() - dt.timedelta(days=debut.weekday())
    semaines = (jour - lundi_debut).days // 7
    if semaines % intervalle:
        return False
    if "UNTIL" in regle:
        fin = _moment(f"UNTIL:{regle['UNTIL']}", fuseau)
        if fin and jour > (fin[0] if fin[1] else fin[0].date()):
            return False
    if "COUNT" in regle:
        passees = sum(
            debut.date() <= lundi_debut + dt.timedelta(days=7 * s + j) < jour
            for s in range(0, semaines + 1, intervalle)
            for j in (jours or {debut.weekday()})
        )
        if passees >= int(regle["COUNT"]):
            return False
    for ligne in c["EXDATE"]:
        tete, _, valeurs = ligne.partition(":")
        for v in valeurs.split(","):
            m = _moment(f"{tete}:{v}", fuseau)
            if m and (m[0] if m[1] else m[0].date()) == jour:
                return False
    return True


def evenements_du_jour(jour: dt.date, conn: sqlite3.Connection | None = None) -> list[dict]:
    """Cours du `jour`, au format des rendez-vous de l'agenda (`debut`/`fin` en `AAAA-MM-JJTHH:MM`),
    avec les séances modifiées si `conn` est donnée. Chaque cours garde son `origine`
    (`AAAA-MM-JJ HH:MM` prévu par le fichier), qui sert à le retrouver pour le modifier."""
    cours = _du_fichier(jour)
    return appliquer(cours, jour, depot.du_jour(conn, jour.isoformat())) if conn else cours


def _du_fichier(jour: dt.date) -> list[dict]:
    fuseau, sortie = tz(), []
    rep = dossier()
    for fichier in sorted(rep.glob("*.ics")) if rep.is_dir() else []:
        tous = _cours(fichier.read_text(encoding="utf-8", errors="replace"))
        # Occurrence déplacée ou annulée dans le Calendrier : elle a son propre événement
        # (RECURRENCE-ID), qui remplace celle de la règle.
        remplacees = {
            (_texte(c, "UID"), str(m[0])[:10])
            for c in tous
            if "RECURRENCE-ID" in c and (m := _moment(c["RECURRENCE-ID"], fuseau))
        }
        for c in tous:
            if c.get("STATUS", "").split(":", 1)[-1].strip().upper() == "CANCELLED":
                continue
            if "RRULE" in c and (_texte(c, "UID"), jour.isoformat()) in remplacees:
                continue
            debut = _moment(c["DTSTART"], fuseau) if "DTSTART" in c else None
            fin = _moment(c["DTEND"], fuseau) if "DTEND" in c else None
            if not debut or debut[1] or not fin or fin[1]:
                continue  # journées entières : rien à éviter
            if not _a_lieu(c, debut[0], jour, fuseau):
                continue
            duree = fin[0] - debut[0]
            d = dt.datetime.combine(jour, debut[0].time())
            sortie.append(
                {
                    "uid": _texte(c, "UID") or f"edt-{fichier.stem}",
                    "titre": _texte(c, "SUMMARY") or "Cours",
                    "lieu": _texte(c, "LOCATION") or None,
                    "journee": False,
                    "debut": d.isoformat(timespec="minutes"),
                    "fin": (d + duree).isoformat(timespec="minutes"),
                    "origine": d.isoformat(sep=" ", timespec="minutes"),
                }
            )
    return sorted(sortie, key=lambda e: e["debut"])


def appliquer(cours: list[dict], jour: dt.date, modifs: list[dict]) -> list[dict]:
    """Cours du fichier pour `jour`, moins les séances déplacées ou annulées, plus celles qui y sont
    déplacées (`modifs` : lignes de `cours_modifies` qui touchent ce jour). Calcul pur."""
    iso = jour.isoformat()
    touchees = {(m["uid"], f"{m['date_origine']} {m['debut_origine']}") for m in modifs}
    sortie = [c for c in cours if (c["uid"], c["origine"]) not in touchees]
    for m in modifs:
        if m["annule"] or m["date"] != iso:
            continue
        sortie.append(
            {
                "uid": m["uid"],
                "titre": m["titre"],
                "lieu": m["lieu"],
                "journee": False,
                "debut": f"{iso}T{m['debut']}",
                "fin": f"{iso}T{m['fin']}",
                "origine": f"{m['date_origine']} {m['debut_origine']}",
                "modifie": True,
            }
        )
    return sorted(sortie, key=lambda e: e["debut"])


def trouver(conn: sqlite3.Connection, jour: dt.date, debut: str) -> dict | None:
    """La séance qui a lieu `jour` à `debut` (HH:MM), modifications comprises."""
    return next(
        (c for c in evenements_du_jour(jour, conn) if c["debut"][11:16] == debut),
        None,
    )


def annulees(conn: sqlite3.Connection, jour: dt.date) -> list[dict]:
    """Séances prévues `jour` par le fichier et annulées (pour les montrer à Claude)."""
    return [m for m in depot.du_jour(conn, jour.isoformat()) if m["annule"]]


def modifier(
    conn: sqlite3.Connection,
    cours: dict,
    *,
    annule: bool = False,
    date: dt.date | None = None,
    debut: str | None = None,
    fin: str | None = None,
    lieu: str | None = None,
    source: str = "discussion",
) -> None:
    """Annule ou déplace la séance `cours` (telle que rendue par `evenements_du_jour`)."""
    date_origine, debut_origine = cours["origine"].split(" ")
    depot.enregistrer(
        conn,
        {
            "uid": cours["uid"],
            "date_origine": date_origine,
            "debut_origine": debut_origine,
            "titre": cours["titre"],
            "annule": int(annule),
            "date": None if annule else (date.isoformat() if date else None),
            "debut": None if annule else debut,
            "fin": None if annule else fin,
            "lieu": None if annule else lieu,
            "source": source,
        },
    )


def retablir_a(conn: sqlite3.Connection, jour: dt.date, debut: str) -> dict | None:
    """Remet comme le prévoit le fichier la séance montrée `jour` à `debut` : déplacée vers ce
    créneau, ou annulée à ce créneau. Renvoie la modification retirée, ou None."""
    iso = jour.isoformat()
    for m in depot.du_jour(conn, iso):
        ici = (m["date"], m["debut"]) == (iso, debut)
        annulee_ici = m["annule"] and (m["date_origine"], m["debut_origine"]) == (iso, debut)
        if ici or annulee_ici:
            depot.retirer(conn, m["uid"], m["date_origine"], m["debut_origine"])
            return m
    return None
