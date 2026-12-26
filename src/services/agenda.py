"""Agenda local (Radicale, CalDAV) : les tâches de Jarvis dans l'app Rappels de l'iPhone, et retour.

Deux collections chez l'utilisateur Radicale :
- `jarvis` (rappels, VTODO) : les tâches hors objectif, synchronisées dans les deux sens. Cocher,
  renommer, dater ou supprimer un rappel sur l'iPhone le fait dans Jarvis, et inversement ; un
  rappel créé dans la liste « Jarvis » de l'iPhone devient une tâche ;
- `ecole` (rappels, VTODO) : devoirs et examens de la page École (« Examen AI03 · … ») et tâches
  de révision du jour (plan de révisions, src/services/revisions.py), dans les deux sens aussi ;
- `objectifs` (rappels, VTODO) : les tâches des objectifs actifs ou en pause, le nom de l'objectif
  dans les notes du rappel ; dans les deux sens (cocher sur l'iPhone fait avancer l'objectif) ;
- `agenda` (événements, VEVENT) : l'agenda de l'app Calendrier ; Jarvis en affiche les rendez-vous
  (page Aujourd'hui, vue Calendrier des tâches), récurrences comprises.

Qui a changé quoi : la table `agenda_taches` garde, pour chaque rappel, sa version sur le serveur
(`etag`) et l'état de la tâche au dernier échange (`empreinte`). Version du serveur changée → le
rappel a été modifié sur l'iPhone : il l'emporte. Sinon, état de la tâche changé → Jarvis envoie.

Activée seulement si `JARVIS_AGENDA=1` (posé par scripts/jarvis-launch.sh quand Radicale est
installé) et si RADICALE_URL, RADICALE_USER et RADICALE_PASSWORD sont dans les secrets : les tests
et l'e2e n'y touchent jamais. Installation : docs/agenda.md.
"""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import logging
import os
import re
import sqlite3
import threading
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Protocol
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests

from src.config import get_secret
from src.core.tz import tz
from src.database.connection import db_session
from src.repositories import objectifs as repo

log = logging.getLogger(__name__)

LISTE_TACHES = "jarvis"
LISTE_ECOLE = "ecole"
LISTE_OBJECTIFS = "objectifs"
PREFIXE_SOIR = "jarvis-soir-"  # rappel de 21 h 45 de la liste Jarvis (src/services/soiree.py)
PREFIXE_ROUTINE = "jarvis-routine-"  # rappels des routines (src/services/rappels.py)
AGENDA = "agenda"
_COLLECTIONS = {
    LISTE_TACHES: ("Jarvis", "VTODO", "#8A5A32FF"),
    LISTE_ECOLE: ("École", "VTODO", "#4F86C6FF"),
    LISTE_OBJECTIFS: ("Objectifs", "VTODO", "#E0B15AFF"),
    AGENDA: ("Agenda", "VEVENT", "#84A98CFF"),
}
# Tâches faites envoyées au premier échange : récentes seulement (pas tout l'historique).
_JOURS_FAITES = 7


# ─── Serveur CalDAV ───────────────────────────────────────────────────────────


class Depot(Protocol):
    """Une liste de rappels sur le serveur : noms (href) et versions (etag)."""

    def lister(self) -> dict[str, str]: ...
    def lire(self, href: str) -> str: ...
    def ecrire(self, href: str, ics: str, etag: str | None = None) -> str | None: ...
    def supprimer(self, href: str) -> None: ...


# Au-delà, une liste vide sur le serveur est prise pour une panne, pas pour des suppressions.
LIENS_MIN_LISTE_VIDE = 3


class ConflitEcriture(Exception):
    """Le rappel a changé sur le serveur entre la lecture et l'écriture (412)."""


_DAV = "{DAV:}"


class DepotCalDAV:
    """Liste `collection` de `utilisateur` sur un serveur CalDAV (Radicale)."""

    def __init__(
        self, url: str, utilisateur: str, mot_de_passe: str, collection: str = LISTE_TACHES
    ):
        self.racine = f"{url.rstrip('/')}/{quote(utilisateur)}/"
        self.url = f"{self.racine}{collection}/"
        self.session = requests.Session()
        self.session.auth = (utilisateur, mot_de_passe)

    def _requete(self, methode: str, url: str, **kw) -> requests.Response:
        r = self.session.request(methode, url, timeout=10, **kw)
        if r.status_code == 412:
            raise ConflitEcriture(url)
        if r.status_code >= 400 and not (methode == "DELETE" and r.status_code == 404):
            raise RuntimeError(f"CalDAV {methode} {url} : {r.status_code}")
        return r

    def liste(self, collection: str) -> DepotCalDAV:
        """La même connexion, sur une autre liste (collection) de l'utilisateur."""
        autre = copy.copy(self)
        autre.url = f"{self.racine}{collection}/"
        return autre

    def preparer(self) -> None:
        """Crée les collections manquantes (liste « Jarvis », agenda « Agenda »)."""
        for nom, (titre, composant, couleur) in _COLLECTIONS.items():
            url = f"{self.racine}{nom}/"
            r = self.session.request("PROPFIND", url, headers={"Depth": "0"}, timeout=10)
            if r.status_code != 404:
                continue
            corps = (
                '<?xml version="1.0" encoding="utf-8"?>'
                '<D:mkcol xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav" '
                'xmlns:I="http://apple.com/ns/ical/"><D:set><D:prop>'
                "<D:resourcetype><D:collection/><C:calendar/></D:resourcetype>"
                f"<D:displayname>{titre}</D:displayname>"
                f'<C:supported-calendar-component-set><C:comp name="{composant}"/>'
                "</C:supported-calendar-component-set>"
                f"<I:calendar-color>{couleur}</I:calendar-color>"
                "</D:prop></D:set></D:mkcol>"
            )
            self._requete(
                "MKCOL", url, data=corps.encode(), headers={"Content-Type": "application/xml"}
            )

    def lister(self) -> dict[str, str]:
        corps = '<?xml version="1.0"?><D:propfind xmlns:D="DAV:"><D:prop><D:getetag/></D:prop></D:propfind>'
        r = self._requete(
            "PROPFIND",
            self.url,
            data=corps,
            headers={"Depth": "1", "Content-Type": "application/xml"},
        )
        items: dict[str, str] = {}
        for rep in ET.fromstring(r.content).iter(f"{_DAV}response"):
            href = unquote(rep.findtext(f"{_DAV}href") or "").rstrip("/").rsplit("/", 1)[-1]
            etag = rep.findtext(f".//{_DAV}getetag")
            if href.endswith(".ics") and etag:
                items[href] = etag
        return items

    def lire(self, href: str) -> str:
        return self._requete("GET", self.url + quote(href)).text

    def ecrire(self, href: str, ics: str, etag: str | None = None) -> str | None:
        entetes = {"Content-Type": "text/calendar; charset=utf-8"}
        if etag:
            entetes["If-Match"] = etag
        r = self._requete("PUT", self.url + quote(href), data=ics.encode("utf-8"), headers=entetes)
        return r.headers.get("ETag")

    def supprimer(self, href: str) -> None:
        self._requete("DELETE", self.url + quote(href))

    def evenements(self, debut: dt.datetime, fin: dt.datetime) -> list[str]:
        """Calendriers (iCalendar) des événements qui touchent [debut, fin[, récurrences dépliées
        par le serveur (chaque occurrence a son DTSTART, en UTC)."""
        a, b = _utc(debut), _utc(fin)
        corps = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<C:calendar-query xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav">'
            f'<D:prop><C:calendar-data><C:expand start="{a}" end="{b}"/></C:calendar-data></D:prop>'
            '<C:filter><C:comp-filter name="VCALENDAR"><C:comp-filter name="VEVENT">'
            f'<C:time-range start="{a}" end="{b}"/></C:comp-filter></C:comp-filter></C:filter>'
            "</C:calendar-query>"
        )
        r = self._requete(
            "REPORT",
            self.url,
            data=corps.encode(),
            headers={"Depth": "1", "Content-Type": "application/xml"},
        )
        return [
            el.text or ""
            for el in ET.fromstring(r.content).iter("{urn:ietf:params:xml:ns:caldav}calendar-data")
        ]


# ─── iCalendar (VTODO) ────────────────────────────────────────────────────────


def _echapper(texte: str) -> str:
    return texte.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _desechapper(texte: str) -> str:
    sortie, i = [], 0
    while i < len(texte):
        c = texte[i]
        if c == "\\" and i + 1 < len(texte):
            suivant = texte[i + 1]
            sortie.append("\n" if suivant in "nN" else suivant)
            i += 2
        else:
            sortie.append(c)
            i += 1
    return "".join(sortie)


def _plier(ligne: str) -> list[str]:
    """Coupe une ligne à 75 octets (RFC 5545), sans couper un caractère UTF-8."""
    morceaux, courant, taille = [], "", 0
    for c in ligne:
        n = len(c.encode("utf-8"))
        if taille + n > (75 if not morceaux else 74):
            morceaux.append(courant)
            courant, taille = "", 0
        courant += c
        taille += n
    morceaux.append(courant)
    return [morceaux[0]] + [" " + m for m in morceaux[1:]]


def _deplier(ics: str) -> list[str]:
    lignes: list[str] = []
    for brute in ics.replace("\r\n", "\n").split("\n"):
        if brute[:1] in (" ", "\t") and lignes:
            lignes[-1] += brute[1:]
        elif brute:
            lignes.append(brute)
    return lignes


def _nom(ligne: str) -> str:
    return ligne.split(":", 1)[0].split(";", 1)[0].upper()


def _utc(moment: dt.datetime) -> str:
    return moment.astimezone(dt.UTC).strftime("%Y%m%dT%H%M%SZ")


def _proprietes(etat: dict, maintenant: dt.datetime) -> list[str]:
    lignes = [f"DTSTAMP:{_utc(maintenant)}", f"SUMMARY:{_echapper(etat['titre'])}"]
    if etat["fait"]:
        lignes += ["STATUS:COMPLETED", f"COMPLETED:{_utc(maintenant)}", "PERCENT-COMPLETE:100"]
    else:
        lignes.append("STATUS:NEEDS-ACTION")
    if etat["echeance"]:
        lignes.append(f"DUE;VALUE=DATE:{etat['echeance'].replace('-', '')}")
    return lignes


def vers_ics(uid: str, etat: dict, maintenant: dt.datetime, distant: str | None = None) -> str:
    """Rappel iCalendar d'une tâche. Avec `distant` (le rappel tel qu'il est sur le serveur), seuls
    titre, statut et échéance sont remplacés : notes, alarmes et priorité posées sur l'iPhone
    restent, et une échéance avec heure est gardée si son jour n'a pas changé."""
    if distant is None:
        corps = [f"UID:{uid}", *_proprietes(etat, maintenant)]
        if etat.get("note"):  # à la création seulement : ensuite, les notes sont à l'iPhone
            corps.append(f"DESCRIPTION:{_echapper(etat['note'])}")
        lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Jarvis//Taches//FR"]
        lignes += ["BEGIN:VTODO", *corps, "END:VTODO", "END:VCALENDAR"]
    else:
        remplacees = {"DTSTAMP", "SUMMARY", "STATUS", "COMPLETED", "PERCENT-COMPLETE", "DUE"}
        lignes, dans_vtodo = [], False
        echeance_gardee = False
        for ligne in _deplier(distant):
            nom = _nom(ligne)
            if ligne.upper() == "BEGIN:VTODO":
                dans_vtodo = True
            elif ligne.upper() == "END:VTODO" and dans_vtodo:
                nouvelles = _proprietes(etat, maintenant)
                if echeance_gardee:
                    nouvelles = [x for x in nouvelles if not x.startswith("DUE")]
                lignes += nouvelles
                dans_vtodo = False
            elif dans_vtodo and nom in remplacees:
                if nom == "DUE" and _date_ical(ligne) == etat["echeance"]:
                    echeance_gardee = True
                    lignes.append(ligne)
                continue
            lignes.append(ligne)
    return "\r\n".join(p for ligne in lignes for p in _plier(ligne)) + "\r\n"


def vtodo_rappel(
    uid: str, titre: str, notes: str, alerte: dt.datetime, maintenant: dt.datetime, url: str = ""
) -> str:
    """Rappel de l'app Rappels qui sonne à `alerte` (avec fuseau)."""
    quand = _utc(alerte)
    corps = [
        f"UID:{uid}@jarvis",
        f"DTSTAMP:{_utc(maintenant)}",
        f"SUMMARY:{_echapper(titre)}",
        f"DESCRIPTION:{_echapper(notes)}",
        "STATUS:NEEDS-ACTION",
        f"DUE:{quand}",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_echapper(titre)}",
        f"TRIGGER;VALUE=DATE-TIME:{quand}",
        "END:VALARM",
    ]
    if url:
        corps.insert(4, f"URL:{url}")
    return ics(["BEGIN:VTODO", *corps, "END:VTODO"])


def _date_ical(ligne: str) -> str | None:
    valeur = ligne.split(":", 1)[1].strip() if ":" in ligne else ""
    if len(valeur) < 8 or not valeur[:8].isdigit():
        return None
    return f"{valeur[:4]}-{valeur[4:6]}-{valeur[6:8]}"


def lire_vtodo(ics: str) -> dict | None:
    """Ce que Jarvis garde d'un rappel : uid, titre, fait, échéance (AAAA-MM-JJ). None sans VTODO."""
    props: dict[str, str] = {}
    dans_vtodo = trouve = False
    for ligne in _deplier(ics):
        if ligne.upper() == "BEGIN:VTODO":
            dans_vtodo = trouve = True
        elif ligne.upper() == "END:VTODO":
            break
        elif dans_vtodo and ":" in ligne:
            props.setdefault(_nom(ligne), ligne)
    if not trouve:
        return None
    valeur = lambda nom: props[nom].split(":", 1)[1] if nom in props else ""  # noqa: E731
    return {
        "uid": valeur("UID").strip(),
        "titre": _desechapper(valeur("SUMMARY")).strip()[:200] or "Sans titre",
        "fait": valeur("STATUS").strip().upper() == "COMPLETED" or "COMPLETED" in props,
        "echeance": _date_ical(props["DUE"]) if "DUE" in props else None,
    }


# ─── Rendez-vous (VEVENT) ─────────────────────────────────────────────────────


def _moment(ligne: str, fuseau: ZoneInfo) -> tuple[dt.datetime | dt.date, bool] | None:
    """Valeur d'un DTSTART/DTEND : (date, True) pour un jour entier, sinon (heure locale naïve, False)."""
    tete, _, valeur = ligne.partition(":")
    valeur = valeur.strip()
    try:
        if (
            "VALUE=DATE" in tete.upper()
            and "VALUE=DATE-TIME" not in tete.upper()
            or len(valeur) == 8
        ):
            return dt.datetime.strptime(valeur[:8], "%Y%m%d").date(), True
        moment = dt.datetime.strptime(valeur[:15], "%Y%m%dT%H%M%S")
    except ValueError:
        return None
    if valeur.endswith("Z"):
        moment = moment.replace(tzinfo=dt.UTC)
    else:
        zone = next(
            (p.split("=", 1)[1] for p in tete.split(";")[1:] if p.upper().startswith("TZID=")), None
        )
        try:
            moment = moment.replace(tzinfo=ZoneInfo(zone.strip('"')) if zone else fuseau)
        except (ZoneInfoNotFoundError, ValueError):  # zone Windows ou inconnue : heure du fuseau
            moment = moment.replace(tzinfo=fuseau)
    return moment.astimezone(fuseau).replace(tzinfo=None), False


def _texte(props: dict[str, str], nom: str) -> str:
    return _desechapper(props[nom].split(":", 1)[1]).strip() if nom in props else ""


def _iso(moment: dt.datetime | dt.date, journee: bool) -> str:
    return moment.isoformat() if journee else moment.isoformat(timespec="minutes")


def lire_vevents(ics: str, fuseau: ZoneInfo) -> list[dict]:
    """Rendez-vous d'un calendrier iCalendar : titre, lieu, début, fin (heure locale `AAAA-MM-JJTHH:MM`,
    ou date `AAAA-MM-JJ` pour un jour entier, fin exclue). Les événements annulés sont omis."""
    evenements, props, dedans = [], {}, False
    for ligne in _deplier(ics):
        haut = ligne.upper()
        if haut == "BEGIN:VEVENT":
            props, dedans = {}, True
        elif haut == "END:VEVENT" and dedans:
            dedans = False
            debut = _moment(props["DTSTART"], fuseau) if "DTSTART" in props else None
            if (
                debut is None
                or props.get("STATUS", "").split(":", 1)[-1].strip().upper() == "CANCELLED"
            ):
                continue
            fin = _moment(props["DTEND"], fuseau) if "DTEND" in props else None
            (d, journee), f = debut, (fin[0] if fin else None)
            if f is None:
                f = d + dt.timedelta(days=1) if journee else d
            evenements.append(
                {
                    "uid": _texte(props, "UID"),
                    "titre": _texte(props, "SUMMARY") or "Sans titre",
                    "lieu": _texte(props, "LOCATION") or None,
                    "journee": journee,
                    "debut": _iso(d, journee),
                    "fin": _iso(f, journee),
                }
            )
        elif dedans and ":" in ligne:
            props.setdefault(_nom(ligne), ligne)
    return evenements


def evenements_entre(depot: DepotCalDAV, debut: dt.date, fin: dt.date) -> list[dict]:
    """Rendez-vous qui touchent les jours `debut` à `fin` (inclus), dans le fuseau configuré, triés
    (journées entières d'abord, puis par heure)."""
    fuseau = tz()
    a = dt.datetime.combine(debut, dt.time(), fuseau)
    b = dt.datetime.combine(fin + dt.timedelta(days=1), dt.time(), fuseau)
    vus, sortie = set(), []
    for ics in depot.evenements(a, b):
        for e in lire_vevents(ics, fuseau):
            cle = (e["uid"], e["debut"])
            if (
                cle not in vus
                and e["debut"][:10] <= fin.isoformat()
                and e["fin"] > debut.isoformat()
            ):
                vus.add(cle)
                sortie.append(e)
    return sorted(sortie, key=lambda e: (e["debut"][:10], not e["journee"], e["debut"]))


def ics(lignes: list[str]) -> str:
    """Calendrier iCalendar de ces lignes (composant compris), pliées à 75 octets."""
    tout = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Jarvis//Agenda//FR",
        *lignes,
        "END:VCALENDAR",
    ]
    return "\r\n".join(p for ligne in tout for p in _plier(ligne)) + "\r\n"


def vers_vevent(uid: str, rdv: dict, maintenant: dt.datetime) -> str:
    """Événement d'un rendez-vous de Jarvis : avec heure (1 h par défaut), ou toute la journée."""
    jour = dt.date.fromisoformat(rdv["date"])
    if rdv.get("heure_debut"):
        debut = dt.datetime.combine(jour, dt.time.fromisoformat(rdv["heure_debut"]), tz())
        fin = (
            dt.datetime.combine(jour, dt.time.fromisoformat(rdv["heure_fin"]), tz())
            if rdv.get("heure_fin")
            else debut + dt.timedelta(hours=1)
        )
        quand = [f"DTSTART:{_utc(debut)}", f"DTEND:{_utc(fin)}"]
    else:
        lendemain = jour + dt.timedelta(days=1)
        quand = [f"DTSTART;VALUE=DATE:{jour:%Y%m%d}", f"DTEND;VALUE=DATE:{lendemain:%Y%m%d}"]
    corps = [
        f"UID:{uid}",
        f"DTSTAMP:{_utc(maintenant)}",
        f"SUMMARY:{_echapper(rdv['titre'])}",
        *quand,
    ]
    if rdv.get("description"):
        corps.append(f"DESCRIPTION:{_echapper(rdv['description'])}")
    return ics(["BEGIN:VEVENT", *corps, "END:VEVENT"])


def _empreinte_rdv(rdv: dict) -> str:
    cle = "\x1f".join(str(rdv.get(k) or "") for k in ("titre", "date", "heure_debut", "heure_fin"))
    return hashlib.sha256(cle.encode()).hexdigest()


def synchroniser_rendez_vous(
    conn: sqlite3.Connection, depot: Depot, maintenant: dt.datetime | None = None
) -> Counter:
    """Rendez-vous de Jarvis (note du jour) → agenda, dans un seul sens : créés, mis à jour s'ils
    changent dans Jarvis, retirés s'ils y sont supprimés. Un événement supprimé sur l'iPhone le reste."""
    maintenant = maintenant or dt.datetime.now(dt.UTC)
    bilan: Counter = Counter()
    rdvs = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM rendez_vous")}
    for lien in [dict(r) for r in conn.execute("SELECT * FROM agenda_rendez_vous")]:
        rdv = rdvs.pop(lien["rdv_id"], None)
        if rdv is None:
            depot.supprimer(lien["href"])
            conn.execute("DELETE FROM agenda_rendez_vous WHERE rdv_id = ?", (lien["rdv_id"],))
            bilan["rdv_retires"] += 1
        elif _empreinte_rdv(rdv) != lien["empreinte"]:
            uid = f"jarvis-rdv-{rdv['id']}@jarvis"
            etag = depot.ecrire(lien["href"], vers_vevent(uid, rdv, maintenant))
            conn.execute(
                "UPDATE agenda_rendez_vous SET etag = ?, empreinte = ? WHERE rdv_id = ?",
                (etag, _empreinte_rdv(rdv), rdv["id"]),
            )
            bilan["rdv_modifies"] += 1
    for rdv in rdvs.values():  # pas encore dans l'agenda
        href, uid = f"jarvis-rdv-{rdv['id']}.ics", f"jarvis-rdv-{rdv['id']}@jarvis"
        etag = depot.ecrire(href, vers_vevent(uid, rdv, maintenant))
        conn.execute(
            "INSERT INTO agenda_rendez_vous (rdv_id, href, etag, empreinte) VALUES (?, ?, ?, ?)",
            (rdv["id"], href, etag, _empreinte_rdv(rdv)),
        )
        bilan["rdv_envoyes"] += 1
    return bilan


# ─── Synchronisation ──────────────────────────────────────────────────────────


def etat_tache(tache: dict) -> dict:
    return {
        "titre": tache["titre"],
        "fait": tache["statut"] == "fait",
        "echeance": (tache["date_echeance"] or "")[:10] or None,
    }


_PREFIXE = re.compile(r"^(?:Devoir|Examen)(?: [A-Z]{2}\d{2})? · ")


def titre_affiche(conn: sqlite3.Connection, tache: dict) -> str:
    """Titre sur l'iPhone : un devoir ou un examen dit ce qu'il est, et son cours (« Examen AI03 · … »)."""
    if not tache.get("genre"):
        return tache["titre"]
    code = None
    if tache.get("cours_id"):
        r = conn.execute(
            "SELECT code FROM cours_ecole WHERE id = ?", (tache["cours_id"],)
        ).fetchone()
        code = r[0] if r else None
    genre = "Examen" if tache["genre"] == "examen" else "Devoir"
    return f"{genre}{f' {code}' if code and code not in tache['titre'] else ''} · {tache['titre']}"


def titre_jarvis(titre: str) -> str:
    """Titre reçu de l'iPhone, sans le préfixe « Devoir · » / « Examen AI03 · » ajouté par Jarvis."""
    return _PREFIXE.sub("", titre, count=1) or titre


def empreinte(etat: dict) -> str:
    cle = f"{etat['titre']}\x1f{int(etat['fait'])}\x1f{etat['echeance'] or ''}"
    return hashlib.sha256(cle.encode()).hexdigest()


def _appliquer(conn: sqlite3.Connection, tache: dict, distant: dict) -> None:
    conn.execute(
        "UPDATE taches SET titre = ?, date_echeance = ? WHERE id = ?",
        (distant["titre"], distant["echeance"], tache["id"]),
    )
    if distant["fait"] != (tache["statut"] == "fait"):
        repo.maj_statut_tache(conn, tache["id"], distant["fait"])


# Tâches de chaque liste : hors objectif ; l'école prend devoirs, examens et révisions du jour.
_SELECTION = {
    LISTE_TACHES: "objectif_id IS NULL AND genre IS NULL "
    "AND id NOT IN (SELECT tache_id FROM revisions_taches)",
    LISTE_ECOLE: "genre IN ('devoir', 'examen') OR id IN (SELECT tache_id FROM revisions_taches)",
    LISTE_OBJECTIFS: "objectif_id IN (SELECT id FROM objectifs WHERE statut IN ('actif', 'en_pause'))",
}


def _a_envoyer(conn: sqlite3.Connection, collection: str) -> list[dict]:
    """Tâches de la liste sans rappel : ouvertes, ou faites depuis peu."""
    return [
        dict(r)
        for r in conn.execute(
            f"SELECT * FROM taches WHERE ({_SELECTION[collection]}) "
            "AND id NOT IN (SELECT tache_id FROM agenda_taches) "
            "AND (statut IN ('todo', 'en_cours') OR (statut = 'fait' "
            f"     AND completed_at >= datetime('now', '-{_JOURS_FAITES} days'))) ORDER BY id"
        )
    ]


def synchroniser(
    conn: sqlite3.Connection,
    depot: Depot,
    maintenant: dt.datetime | None = None,
    collection: str = LISTE_TACHES,
) -> Counter:
    """Un échange complet avec une liste de rappels. Renvoie ce qui a été fait, compté."""
    maintenant = maintenant or dt.datetime.now(dt.UTC)
    bilan: Counter = Counter()
    distants = depot.lister()
    liens = {
        r["href"]: dict(r)
        for r in conn.execute("SELECT * FROM agenda_taches WHERE collection = ?", (collection,))
    }
    if not distants and len(liens) >= LIENS_MIN_LISTE_VIDE:
        # Liste vide alors que Jarvis y connaît plusieurs rappels : bien plus probablement un
        # Radicale réinstallé ou restauré qu'une liste vidée sur l'iPhone. On ne touche à rien,
        # sinon toutes ces tâches seraient annulées d'un coup.
        log.error(
            "Agenda : la liste « %s » est vide sur le serveur alors que Jarvis y connaît %s rappels ;"
            " échange suspendu pour cette liste, aucune tâche annulée.",
            collection,
            len(liens),
        )
        bilan["liste_vide_ignoree"] += 1
        return bilan

    def envoi(tache: dict) -> dict:
        etat = {**etat_tache(tache), "titre": titre_affiche(conn, tache)}
        if tache.get("objectif_id"):
            r = conn.execute(
                "SELECT titre FROM objectifs WHERE id = ?", (tache["objectif_id"],)
            ).fetchone()
            etat["note"] = f"Objectif : {r[0]}" if r else None
        return etat

    def recu(ics: str) -> dict | None:
        distant = lire_vtodo(ics)
        if distant:
            distant["titre"] = titre_jarvis(distant["titre"])
        return distant

    def oublier(href: str) -> None:
        conn.execute("DELETE FROM agenda_taches WHERE href = ?", (href,))

    for href, lien in liens.items():
        tache = repo.tache(conn, lien["tache_id"])
        supprimee_ici = tache is None or tache["statut"] == "annule"
        if href not in distants:  # rappel supprimé sur l'iPhone
            if not supprimee_ici:
                repo.annuler_tache(conn, tache["id"])
                bilan["supprimees_dans_jarvis"] += 1
            oublier(href)
        elif supprimee_ici:  # tâche supprimée dans Jarvis
            depot.supprimer(href)
            oublier(href)
            bilan["supprimees_sur_iphone"] += 1
        elif distants[href] != lien["etag"]:  # rappel modifié sur l'iPhone : il l'emporte
            distant = recu(depot.lire(href))
            if distant is None:
                continue
            _appliquer(conn, tache, distant)
            conn.execute(
                "UPDATE agenda_taches SET etag = ?, empreinte = ? WHERE href = ?",
                (distants[href], empreinte(distant), href),
            )
            bilan["recues"] += 1
        elif empreinte(etat := etat_tache(tache)) != lien["empreinte"]:  # changée dans Jarvis
            try:
                ics = vers_ics(lien["uid"], envoi(tache), maintenant, depot.lire(href))
                etag = depot.ecrire(href, ics, lien["etag"])
            except ConflitEcriture:
                continue  # modifié sur l'iPhone entre-temps : le prochain échange le reçoit
            conn.execute(
                "UPDATE agenda_taches SET etag = ?, empreinte = ? WHERE href = ?",
                (etag, empreinte(etat), href),
            )
            bilan["envoyees"] += 1

    for tache in _a_envoyer(conn, collection):  # nouvelles tâches de Jarvis
        uid = f"jarvis-tache-{tache['id']}@jarvis"
        href = f"jarvis-tache-{tache['id']}.ics"
        etag = depot.ecrire(href, vers_ics(uid, envoi(tache), maintenant))
        conn.execute(
            "INSERT INTO agenda_taches (href, uid, tache_id, etag, empreinte, collection) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (href, uid, tache["id"], etag, empreinte(etat_tache(tache)), collection),
        )
        bilan["creees_sur_iphone"] += 1

    for href in distants.keys() - liens.keys():  # rappels créés sur l'iPhone
        if href.startswith((PREFIXE_SOIR, PREFIXE_ROUTINE)):
            continue  # rappels écrits par soiree.py et rappels.py, pas des tâches
        if conn.execute("SELECT 1 FROM agenda_taches WHERE href = ?", (href,)).fetchone():
            continue  # créé juste au-dessus
        distant = recu(depot.lire(href))
        if distant is None:
            continue
        tid = repo.inserer_tache(conn, None, distant["titre"], 3, distant["echeance"])
        if distant["fait"]:
            repo.maj_statut_tache(conn, tid, True)
        conn.execute(
            "INSERT INTO agenda_taches (href, uid, tache_id, etag, empreinte, collection) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (href, distant["uid"] or href, tid, distants[href], empreinte(distant), collection),
        )
        bilan["creees_dans_jarvis"] += 1
    return bilan


# ─── Tâche de fond ────────────────────────────────────────────────────────────

_reveil = threading.Event()
_arret = threading.Event()
_verrou = threading.Lock()
etat_synchro: dict = {"actif": False, "derniere": None, "erreur": None}


def depot_configure(collection: str = LISTE_TACHES) -> DepotCalDAV | None:
    """Une liste du serveur des secrets, ou None si l'agenda n'est pas activé (en-tête du module)."""
    if os.environ.get("JARVIS_AGENDA") != "1":
        return None
    url, utilisateur, mdp = (get_secret("radicale", k) for k in ("url", "user", "password"))
    return DepotCalDAV(url, utilisateur, mdp, collection) if url and utilisateur and mdp else None


def depot_agenda() -> DepotCalDAV | None:
    """L'agenda des rendez-vous (app Calendrier), ou None si l'agenda n'est pas activé."""
    return depot_configure(AGENDA)


def synchroniser_maintenant(depot: DepotCalDAV) -> Counter:
    """Échange les listes de rappels (tâches, école, objectifs) avec le serveur de `depot`."""
    bilan: Counter = Counter()
    with _verrou:
        depot.preparer()
        for collection in (LISTE_TACHES, LISTE_ECOLE, LISTE_OBJECTIFS):
            with db_session() as conn:
                bilan += synchroniser(conn, depot.liste(collection), collection=collection)
        # importés ici : ces modules s'appuient sur celui-ci
        from src.services import planificateur, rappels, soiree

        with db_session() as conn:
            bilan += synchroniser_rendez_vous(conn, depot.liste(AGENDA))
            bilan += planificateur.synchroniser_plan(conn, depot.liste(AGENDA))
            if soiree.rappel_du_soir(conn, depot.liste(LISTE_TACHES), depot.liste(AGENDA)):
                bilan["rappel_du_soir"] += 1
            if n := rappels.preparer(conn, depot.liste(LISTE_TACHES)):
                bilan["rappels_de_routine"] += n
    return bilan


def signaler() -> None:
    """Une tâche vient de changer dans Jarvis : échange au plus vite (sans attendre la minute)."""
    _reveil.set()


def demarrer(intervalle: float = 60) -> bool:
    """Lance l'échange en tâche de fond (toutes les `intervalle` secondes, et après chaque
    changement signalé). False si l'agenda n'est pas activé."""
    depot = depot_configure()
    if depot is None:
        return False
    _arret.clear()

    def boucle() -> None:
        while not _arret.is_set():
            try:
                bilan = synchroniser_maintenant(depot)
                etat_synchro.update(
                    derniere=dt.datetime.now().isoformat(timespec="seconds"), erreur=None
                )
                if bilan:
                    log.info("Agenda : %s", dict(bilan))
            except Exception as exc:  # serveur éteint, réseau : on réessaie au tour suivant
                etat_synchro["erreur"] = str(exc)
                log.warning("Agenda : échange impossible (%s)", exc)
            _reveil.wait(intervalle)
            _reveil.clear()

    etat_synchro["actif"] = True
    threading.Thread(target=boucle, name="agenda", daemon=True).start()
    return True


def arreter() -> None:
    _arret.set()
    _reveil.set()
    etat_synchro["actif"] = False
