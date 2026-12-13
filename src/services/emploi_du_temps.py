"""Emploi du temps de l'école : fichiers .ics exportés du calendrier de l'iPhone (ou de l'ENT).

Les fichiers sont dans le dossier `JARVIS_EDT` (par défaut `~/.config/jarvis/emploi-du-temps/`,
hors dépôt : c'est personnel). Le planificateur évite ces cours comme des rendez-vous.

Répétitions comprises : `RRULE:FREQ=WEEKLY` avec `BYDAY`, `INTERVAL`, `UNTIL` ou `COUNT`, et les
jours retirés par `EXDATE`. Une autre règle est ignorée (journalisée), l'événement compte alors une
seule fois. Pas de serveur ici : un emploi du temps change peu, on relit les fichiers à chaque plan.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
from pathlib import Path

from src.core.tz import tz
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
    intervalle = int(regle.get("INTERVAL", "1") or 1)
    semaines = (jour - debut.date()).days // 7
    if semaines % intervalle:
        return False
    if "UNTIL" in regle:
        fin = _moment(f"UNTIL:{regle['UNTIL']}", fuseau)
        if fin and jour > (fin[0] if fin[1] else fin[0].date()):
            return False
    if "COUNT" in regle and semaines // intervalle >= int(regle["COUNT"]) * max(len(jours), 1):
        return False  # approximation : COUNT compté en semaines × jours
    for ligne in c["EXDATE"]:
        tete, _, valeurs = ligne.partition(":")
        for v in valeurs.split(","):
            m = _moment(f"{tete}:{v}", fuseau)
            if m and (m[0] if m[1] else m[0].date()) == jour:
                return False
    return True


def evenements_du_jour(jour: dt.date) -> list[dict]:
    """Cours du `jour`, au format des rendez-vous de l'agenda (`debut`/`fin` en `AAAA-MM-JJTHH:MM`)."""
    fuseau, sortie = tz(), []
    rep = dossier()
    for fichier in sorted(rep.glob("*.ics")) if rep.is_dir() else []:
        for c in _cours(fichier.read_text(encoding="utf-8", errors="replace")):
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
                }
            )
    return sorted(sortie, key=lambda e: e["debut"])
