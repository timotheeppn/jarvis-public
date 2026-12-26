"""Rappels des routines dans l'app Rappels (liste « Jarvis »), comme le rappel du soir (soiree.py).

L'iPhone relève la liste de temps en temps, pas à la seconde : un rappel de routine y est donc posé
à l'avance, dès le début de la journée, avec une alarme à l'heure dite. À chaque échange de l'agenda
(toutes les minutes) il est ajouté, corrigé ou retiré : « si je n'ai pas fait de sport » disparaît
dès que la séance est notée. Coché ou supprimé sur l'iPhone, il n'est plus touché.

Ce qui n'est connu qu'au dernier moment (réponse de Claude, essai à la main) sonne `DELAI` plus
tard, le temps que l'iPhone relève la liste. Sans agenda configuré, tout part dans les
notifications de Jarvis (`/api/v1/notifications`).
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import sqlite3

from src.core.tz import tz
from src.repositories import automatisations as depot
from src.repositories import notifications
from src.services import agenda, routines

log = logging.getLogger(__name__)

DELAI = dt.timedelta(minutes=15)
_PREVU = re.compile(rf"{agenda.PREFIXE_ROUTINE}(\d{{4}}-\d\d-\d\d)-(\d+)-(\d+)\.ics")
_ecrits: dict[str, tuple] = {}  # href → contenu envoyé


def href(routine_id: int, etape: int, jour: dt.date) -> str:
    return f"{agenda.PREFIXE_ROUTINE}{jour}-{routine_id}-{etape}.ics"


def _ecrire(
    liste: agenda.Depot, nom: str, titre: str, notes: str, alerte: dt.datetime, instant: dt.datetime
) -> None:
    uid = nom.removesuffix(".ics")
    liste.ecrire(nom, agenda.vtodo_rappel(uid, titre, notes, alerte, instant))


def preparer(
    conn: sqlite3.Connection, liste: agenda.Depot, maintenant: dt.datetime | None = None
) -> int:
    """Met les rappels du jour à venir en accord avec les routines ; nombre de changements."""
    maintenant = maintenant or dt.datetime.now(dt.UTC)
    local = maintenant.astimezone(tz())
    jour, heure = local.date(), f"{local:%H:%M}"
    toutes = {r["id"]: r for r in depot.liste(conn, routines.TABLE)}
    voulus: dict[str, tuple] = {}
    for r in toutes.values():
        if r["heure"] <= heure or not routines.a_venir(r, jour):
            continue
        if not routines.condition_remplie(conn, r["condition"], jour):
            continue
        for n, e in enumerate(json.loads(r["etapes"])):
            if e["type"] == "rappel":
                voulus[href(r["id"], n, jour)] = (e["texte"], f"Routine « {r['nom']} »", r["heure"])

    changes = 0
    presents = liste.lister()
    avant_hier = f"{agenda.PREFIXE_ROUTINE}{jour - dt.timedelta(days=1)}"
    for nom in presents:
        if not nom.startswith(agenda.PREFIXE_ROUTINE):
            continue
        perime = nom < avant_hier
        if (m := _PREVU.fullmatch(nom)) and m[1] == jour.isoformat() and nom not in voulus:
            r = toutes.get(int(m[2]))
            perime = r is None or r["heure"] > heure  # pas encore sonné et plus voulu
        if perime:
            liste.supprimer(nom)
            _ecrits.pop(nom, None)
            changes += 1
    for nom in [n for n in _ecrits if n < avant_hier]:
        del _ecrits[nom]

    for nom, contenu in voulus.items():
        if _ecrits.get(nom) == contenu:
            continue
        if nom in presents:
            distant = agenda.lire_vtodo(liste.lire(nom))
            if distant and distant["fait"]:  # coché sur l'iPhone : on n'y touche plus
                _ecrits[nom] = contenu
                continue
        titre, notes, h = contenu
        alerte = dt.datetime.combine(jour, dt.time.fromisoformat(h), tz())
        _ecrire(liste, nom, titre, notes, alerte, maintenant)
        _ecrits[nom] = contenu
        changes += 1
    return changes


def envoyer(
    conn: sqlite3.Connection,
    titre: str,
    notes: str,
    maintenant: dt.datetime,
    prevu: str | None = None,
) -> None:
    """Rappel immédiat. `prevu` : href d'un rappel de routine ; déjà posé à l'avance par
    `preparer`, il n'est pas envoyé une seconde fois."""
    serveur = agenda.depot_configure()
    if serveur is not None:
        try:
            liste = serveur.liste(agenda.LISTE_TACHES)
            if prevu and (prevu in _ecrits or prevu in liste.lister()):
                return
            instant = maintenant.replace(tzinfo=tz())
            nom = prevu or f"{agenda.PREFIXE_ROUTINE}{instant:%Y-%m-%d-direct-%H%M%S%f}.ics"
            _ecrire(liste, nom, titre, notes, instant + DELAI, instant)
            if prevu:
                _ecrits[prevu] = (titre, notes)
            return
        except Exception as exc:  # serveur éteint : la notification de Jarvis prend le relais
            log.warning("Rappel de routine non posé dans l'agenda (%s)", exc)
    notifications.ajouter(conn, "routine", titre, notes)
