"""Rappel du soir : chaque jour à 21 h 45, une notification de l'app Rappels (liste « Jarvis »).

Elle pousse à remplir la journée dans Jarvis (champs du journal encore vides) et annonce ce qui
arrive le lendemain : rendez-vous de l'agenda, tâches, devoirs et examens à échéance, séances du
plan de révisions. Le rappel est un VTODO `jarvis-soir-AAAA-MM-JJ.ics` avec échéance et alarme à
21 h 45 ; il est réécrit à chaque échange de l'agenda (toutes les minutes) quand son contenu change,
jusqu'à l'heure. Coché sur l'iPhone, il n'est plus touché ; celui de la veille est retiré.

Il n'est pas une tâche de Jarvis : la synchronisation des listes l'ignore (agenda.PREFIXE_SOIR).
L'adresse de Jarvis mise dans le rappel vient de `JARVIS_URL` (secrets.env), facultative.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import sqlite3

from src.config import get_secret
from src.core.tz import tz
from src.jarvis import compagnon
from src.services import agenda, revisions
from src.services import journal as journal_svc

HEURE = dt.time(21, 45)
_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
         "octobre", "novembre", "décembre")  # fmt: skip

_ecrits: dict[str, str] = {}  # href → empreinte du dernier contenu envoyé


def _jour_fr(jour: dt.date) -> str:
    return f"{_JOURS[jour.weekday()]} {jour.day} {_MOIS[jour.month - 1]}"


def elements_du_lendemain(
    conn: sqlite3.Connection, demain: dt.date, evenements: list[dict], plans: dict[str, dict]
) -> list[str]:
    """Ce qui arrive `demain`, une ligne par élément : rendez-vous (par heure), puis tâches à
    échéance (devoirs et examens préfixés), puis séances de révision prévues."""
    lignes = []
    for e in evenements:
        heure = "" if e.get("journee") else f"{e['debut'][11:16]} "
        lignes.append(f"{heure}{e['titre']}")
    for r in conn.execute(
        "SELECT * FROM taches WHERE date(date_echeance) = ? AND statut IN ('todo', 'en_cours') "
        "AND id NOT IN (SELECT tache_id FROM revisions_taches) ORDER BY genre IS NULL, priorite, id",
        (demain.isoformat(),),
    ):
        lignes.append(agenda.titre_affiche(conn, dict(r)))
    for plan in plans.values():
        for j in plan.get("jours", []):
            if j.get("date") == demain.isoformat():
                for t in j.get("taches", []):
                    lignes.append(revisions.titre_seance(t))
    return lignes


def contenu(
    manquants: list[str], demain: dt.date, elements: list[str], url: str
) -> tuple[str, str]:
    """(titre, notes) du rappel. Le titre seul s'affiche dans la notification : il dit l'essentiel."""
    if manquants:
        n = len(manquants)
        titre = f"Remplis ta journée dans Jarvis ({n} champ{'s' if n > 1 else ''} vide{'s' if n > 1 else ''})"
    else:
        titre = "Journée remplie dans Jarvis"
    if elements:
        titre += f" · demain : {elements[0]}" + (
            f" +{len(elements) - 1}" if len(elements) > 1 else ""
        )
    notes = []
    if manquants:
        notes.append("À remplir pour aujourd'hui : " + ", ".join(manquants) + ".")
    if elements:
        notes.append(f"Demain, {_jour_fr(demain)} :\n" + "\n".join(f"• {e}" for e in elements))
    else:
        notes.append(f"Rien de prévu demain ({_jour_fr(demain)}).")
    if url:
        notes.append(url)
    return titre[:250], "\n\n".join(notes)


def vers_vtodo(jour: dt.date, titre: str, notes: str, url: str, maintenant: dt.datetime) -> str:
    alerte = agenda._utc(dt.datetime.combine(jour, HEURE, tz()))
    corps = [
        f"UID:{agenda.PREFIXE_SOIR}{jour}@jarvis",
        f"DTSTAMP:{agenda._utc(maintenant)}",
        f"SUMMARY:{agenda._echapper(titre)}",
        f"DESCRIPTION:{agenda._echapper(notes)}",
        "STATUS:NEEDS-ACTION",
        f"DUE:{alerte}",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{agenda._echapper(titre)}",
        f"TRIGGER;VALUE=DATE-TIME:{alerte}",
        "END:VALARM",
    ]
    if url:
        corps.insert(4, f"URL:{url}")
    return agenda.ics(["BEGIN:VTODO", *corps, "END:VTODO"])


def rappel_du_soir(
    conn: sqlite3.Connection,
    liste: agenda.Depot,
    calendrier: agenda.DepotCalDAV | None,
    maintenant: dt.datetime | None = None,
    plans: dict[str, dict] | None = None,
) -> bool:
    """Crée ou met à jour le rappel de ce soir dans `liste`. True s'il a été écrit."""
    maintenant = maintenant or dt.datetime.now(dt.UTC)
    local = maintenant.astimezone(tz())
    jour, demain = local.date(), local.date() + dt.timedelta(days=1)
    href = f"{agenda.PREFIXE_SOIR}{jour}.ics"
    presents = liste.lister()
    for ancien in presents:
        if ancien.startswith(agenda.PREFIXE_SOIR) and ancien < href:
            liste.supprimer(ancien)
    if local.time() >= HEURE:
        return False  # l'heure est passée : la notification est partie (ou trop tard pour elle)

    remplis = compagnon.champs_remplis(journal_svc.lire(jour))
    manquants = [lib for cle, lib in compagnon.CHAMPS_ATTENDUS.items() if not remplis[cle]]
    evenements = agenda.evenements_entre(calendrier, demain, demain) if calendrier else []
    elements = elements_du_lendemain(
        conn, demain, evenements, revisions.plans() if plans is None else plans
    )
    url = get_secret("jarvis", "url")
    titre, notes = contenu(manquants, demain, elements, url)
    empreinte = hashlib.sha256(f"{titre}\x1f{notes}".encode()).hexdigest()
    if _ecrits.get(href) == empreinte:
        return False
    if href in presents:
        distant = agenda.lire_vtodo(liste.lire(href))
        if distant and distant["fait"]:  # coché sur l'iPhone : on n'y touche plus
            _ecrits[href] = empreinte
            return False
    liste.ecrire(href, vers_vtodo(jour, titre, notes, url, maintenant))
    _ecrits[href] = empreinte
    return True
