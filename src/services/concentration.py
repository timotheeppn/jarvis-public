"""Chrono de concentration de Jarvis.

Sessions dans `focus_sessions` : début à la seconde (le chrono survit à un rechargement), domaine,
objectif lié ; la durée s'ajoute au `focus_min` du journal du jour.
"""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.services import journal as journal_svc


class ConcentrationImpossible(ValueError):
    """Action impossible dans l'état courant (déjà lancé, rien à arrêter…) : 409 côté API."""

    pass


def _active(conn) -> dict | None:
    """Session ouverte (sans heure de fin), ou None. Invariant : au plus une à la fois."""
    r = conn.execute("SELECT * FROM focus_sessions WHERE heure_fin IS NULL").fetchone()
    return dict(r) if r else None


def _debut(session: dict) -> dt.datetime:
    """Début en heure locale « naïve » (sans fuseau), comme les autres colonnes de la table."""
    if session.get("debut_ts"):
        return dt.datetime.fromisoformat(session["debut_ts"]).replace(tzinfo=None)
    return dt.datetime.fromisoformat(f"{session['date_session']}T{session['heure_debut']}:00")


def _secondes(maintenant: dt.datetime, session: dict) -> float:
    """Secondes écoulées depuis le début de la session, jamais négatives (horloge reculée)."""
    return max((maintenant.replace(tzinfo=None) - _debut(session)).total_seconds(), 0)


def active(maintenant: dt.datetime) -> dict | None:
    """Session en cours avec `ecoule_s` calculé par le serveur.

    L'interface ne fait que décompter à partir de cette valeur : elle ne dérive pas et le
    chrono survit à un rechargement ou à un onglet en arrière-plan. Après une pause, le temps
    fait avant elle est compris.
    """
    with db_session() as conn:
        s = _active(conn)
        cumul = _pause(conn)["chrono_cumul_s"]
    if not s:
        return None
    return {**_public(s), "ecoule_s": cumul + int(_secondes(maintenant, s))}


def _pause(conn) -> dict:
    """Pause du chrono : `chrono_cumul_s` et `chrono_session_id` (None : pas en pause)."""
    return dict(
        conn.execute(
            "SELECT chrono_cumul_s, chrono_session_id FROM minuteur_etat WHERE id = 1"
        ).fetchone()
    )


def _ecrire_pause(conn, cumul_s: int, session_id: int | None) -> None:
    conn.execute(
        "UPDATE minuteur_etat SET chrono_cumul_s = ?, chrono_session_id = ? WHERE id = 1",
        (cumul_s, session_id),
    )


def _session_en_pause(conn) -> dict | None:
    """Session close par la pause du chrono, ou None."""
    r = conn.execute(
        "SELECT * FROM focus_sessions WHERE id = ?", (_pause(conn)["chrono_session_id"],)
    ).fetchone()
    return dict(r) if r else None


def en_pause(maintenant: dt.datetime) -> dict | None:
    """Chrono en pause, avec le temps déjà fait (`ecoule_s`) : le même sur tous les appareils.

    Une pause oubliée la veille ne compte plus : ses sessions sont déjà enregistrées.
    """
    with db_session() as conn:
        s = _session_en_pause(conn)
        cumul = _pause(conn)["chrono_cumul_s"]
    if not s or s["date_session"] != maintenant.date().isoformat():
        return None
    return {**_public(s), "ecoule_s": cumul}


def _public(s: dict) -> dict:
    """Forme renvoyée à l'interface (heure de début exacte si connue)."""
    return {
        "id": s["id"],
        "date": s["date_session"],
        "debut": s.get("debut_ts") or f"{s['date_session']}T{s['heure_debut']}:00",
        "heure_debut": s["debut_ts"][11:16] if s.get("debut_ts") else s["heure_debut"],
        "heure_fin": s["heure_fin"],
        "duree_min": s["duree_min"],
        "domaine": s.get("domaine"),
        "objectif_id": s.get("objectif_id"),
    }


def demarrer(
    maintenant: dt.datetime, domaine: str | None, objectif_id: int | None, cumul_s: int = 0
) -> dict:
    """Ouvre une session à `maintenant` ; `cumul_s` : temps déjà fait avant une pause.

    Cas limites : refus si une session est déjà ouverte (chrono ou minuteur) ou si l'objectif
    lié n'existe pas.
    """
    date_session = maintenant.date().isoformat()
    with db_session() as conn:
        if _active(conn):
            raise ConcentrationImpossible("Une session est déjà en cours.")
        if (
            objectif_id is not None
            and not conn.execute("SELECT 1 FROM objectifs WHERE id = ?", (objectif_id,)).fetchone()
        ):
            raise ConcentrationImpossible("Objectif introuvable.")
        # La table impose une seule session par minute de début (contrainte historique). Une reprise
        # dans la même minute prend la minute libre suivante ; l'heure exacte reste dans debut_ts.
        heure = maintenant.replace(second=0, microsecond=0, tzinfo=None)
        while conn.execute(
            "SELECT 1 FROM focus_sessions WHERE date_session = ? AND heure_debut = ? "
            "AND source = 'local_cli'",
            (date_session, heure.strftime("%H:%M")),
        ).fetchone():
            heure += dt.timedelta(minutes=1)
        num = conn.execute(
            "SELECT COALESCE(MAX(numero_session), 0) + 1 FROM focus_sessions"
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO focus_sessions (numero_session, date_session, heure_debut, channel, "
            "source, domaine, objectif_id, debut_ts) "
            "VALUES (?, ?, ?, 'jarvis', 'local_cli', ?, ?, ?)",
            (
                num,
                date_session,
                heure.strftime("%H:%M"),
                domaine,
                objectif_id,
                maintenant.replace(tzinfo=None, microsecond=0).isoformat(),
            ),
        )
        _ecrire_pause(conn, cumul_s, None)
        s = _active(conn)
    return {**_public(s), "ecoule_s": cumul_s}


def reprendre(maintenant: dt.datetime) -> dict:
    """Reprend le chrono en pause : nouvelle session, même domaine, compteur là où il était."""
    s = en_pause(maintenant)
    if not s:
        raise ConcentrationImpossible("Le chrono n'est pas en pause.")
    return demarrer(maintenant, s["domaine"], s["objectif_id"], s["ecoule_s"])


def arreter(maintenant: dt.datetime, pause: bool = False) -> dict:
    """Ferme la session et ajoute sa durée au journal du jour de la session.

    `pause` : garde en plus le temps affiché, pour `reprendre`. Arrêter un chrono déjà en pause
    remet seulement le compteur à zéro : sa session est déjà enregistrée.
    """
    with db_session() as conn:
        s = _active(conn)
        if not s and not pause and (close := _session_en_pause(conn)):
            _ecrire_pause(conn, 0, None)
            return _public(close)
        if not s:
            raise ConcentrationImpossible("Aucune session en cours.")
        secondes = _secondes(maintenant, s)
        duree_min = round(secondes / 60, 1)
        # Ne clore que si elle est encore ouverte : deux écrans qui arrêtent au même instant ont
        # pu lire tous deux la session ouverte (la lecture précède la transaction). Un seul
        # l'arrête et ajoute sa durée au journal ; l'autre la voit déjà arrêtée.
        if not conn.execute(
            "UPDATE focus_sessions SET heure_fin = ?, duree_min = ? WHERE id = ? AND heure_fin IS NULL",
            (maintenant.strftime("%H:%M"), duree_min, s["id"]),
        ).rowcount:
            raise ConcentrationImpossible("Aucune session en cours.")
        if pause:
            _ecrire_pause(conn, _pause(conn)["chrono_cumul_s"] + int(secondes), s["id"])
        else:
            _ecrire_pause(conn, 0, None)
        s = dict(conn.execute("SELECT * FROM focus_sessions WHERE id = ?", (s["id"],)).fetchone())
    ajouter_au_journal(s["date_session"], duree_min)
    return _public(s)


def ajouter_au_journal(date_entry: str, minutes: float) -> int:
    """Ajoute `minutes` (arrondies) au focus_min du jour, sans toucher aux autres champs."""
    existant = journal_svc.lire(date_entry) or {}
    fusion = {k: existant.get(k) for k in journal_svc.normaliser({})}
    fusion["focus_min"] = min((existant.get("focus_min") or 0) + round(minutes), 1440)
    journal_svc.enregistrer(date_entry, fusion)
    return fusion["focus_min"]


def du_jour(jour: dt.date) -> list[dict]:
    """Sessions commencées ce jour-là, dans l'ordre chronologique."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM focus_sessions WHERE date_session = ? ORDER BY COALESCE(debut_ts, heure_debut)",
            (jour.isoformat(),),
        ).fetchall()
    return [_public(dict(r)) for r in rows]


def ajouter_manuel(
    maintenant: dt.datetime,
    minutes: int,
    domaine: str | None,
    jour: dt.date | None = None,
    debut_reel: dt.datetime | None = None,
) -> dict:
    """Enregistre du temps de concentration fait sans le chrono (ex. une heure en bibliothèque).

    Une session close (source « manual ») est créée pour l'historique et le bilan, et
    les minutes s'ajoutent au journal du jour choisi (`jour`, aujourd'hui par défaut) comme pour
    un arrêt du chrono. Aujourd'hui, la session finit maintenant ; un jour passé, elle finit à
    23 h 59 (l'heure exacte n'est pas connue). Refus d'un jour futur. La session prend la
    première minute de début libre (même contrainte d'unicité que le chrono).

    `debut_reel` : heure de début connue (séance chronométrée hors ligne).
    La séance est alors datée de ce jour-là, et un renvoi de la même séance (même début, même
    durée) est ignoré : `deja` vaut True et rien n'est ajouté au journal.
    """
    if not isinstance(minutes, int) or not 1 <= minutes <= 720:
        raise ConcentrationImpossible("Durée : entre 1 et 720 minutes.")
    if debut_reel is not None:
        return _ajouter_seance(maintenant, minutes, domaine, debut_reel)
    fin = maintenant.replace(tzinfo=None, microsecond=0)
    if jour is not None and jour > fin.date():
        raise ConcentrationImpossible("Impossible de noter de la concentration dans le futur.")
    if jour is not None and jour < fin.date():
        fin = dt.datetime.combine(jour, dt.time(23, 59))
    debut = fin - dt.timedelta(minutes=minutes)
    if debut.date() != fin.date():  # pas de session à cheval sur minuit : on la fait partir à 0 h
        debut = dt.datetime.combine(fin.date(), dt.time(0))
    date_session = fin.date().isoformat()
    with db_session() as conn:
        heure = debut.replace(second=0)
        while conn.execute(
            "SELECT 1 FROM focus_sessions WHERE date_session = ? AND heure_debut = ? AND source = 'manual'",
            (date_session, heure.strftime("%H:%M")),
        ).fetchone():
            heure += dt.timedelta(minutes=1)
        num = conn.execute(
            "SELECT COALESCE(MAX(numero_session), 0) + 1 FROM focus_sessions"
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO focus_sessions (numero_session, date_session, heure_debut, heure_fin, duree_min, "
            "channel, source, domaine, debut_ts) "
            "VALUES (?, ?, ?, ?, ?, 'jarvis', 'manual', ?, ?)",
            (
                num,
                date_session,
                heure.strftime("%H:%M"),
                fin.strftime("%H:%M"),
                float(minutes),
                domaine,
                debut.isoformat(),
            ),
        )
    focus = ajouter_au_journal(date_session, minutes)
    return {"date": date_session, "minutes": minutes, "journal_focus_min": focus}


def _ajouter_seance(
    maintenant: dt.datetime, minutes: int, domaine: str | None, debut: dt.datetime
) -> dict:
    """Séance dont l'heure de début est connue (voir `ajouter_manuel`)."""
    if debut.tzinfo is not None:  # heure avec fuseau : ramenée à l'heure locale de Jarvis
        debut = debut.astimezone(maintenant.tzinfo)
    debut = debut.replace(tzinfo=None, second=0, microsecond=0)
    fin = debut + dt.timedelta(minutes=minutes)
    if fin > maintenant.replace(tzinfo=None) + dt.timedelta(minutes=2):  # horloges un peu décalées
        raise ConcentrationImpossible("Impossible de noter de la concentration dans le futur.")
    if fin.date() != debut.date():  # pas de session à cheval sur minuit : on la coupe à 23 h 59
        fin = dt.datetime.combine(debut.date(), dt.time(23, 59))
    date_session = debut.date().isoformat()
    with db_session() as conn:
        if conn.execute(
            "SELECT 1 FROM focus_sessions WHERE source = 'manual' AND debut_ts = ? AND duree_min = ?",
            (debut.isoformat(), float(minutes)),
        ).fetchone():
            return {"date": date_session, "minutes": minutes, "deja": True}
        heure = debut
        while conn.execute(
            "SELECT 1 FROM focus_sessions WHERE date_session = ? AND heure_debut = ? AND source = 'manual'",
            (date_session, heure.strftime("%H:%M")),
        ).fetchone():
            heure += dt.timedelta(minutes=1)
        num = conn.execute(
            "SELECT COALESCE(MAX(numero_session), 0) + 1 FROM focus_sessions"
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO focus_sessions (numero_session, date_session, heure_debut, heure_fin, duree_min, "
            "channel, source, domaine, debut_ts) "
            "VALUES (?, ?, ?, ?, ?, 'jarvis', 'manual', ?, ?)",
            (
                num,
                date_session,
                heure.strftime("%H:%M"),
                fin.strftime("%H:%M"),
                float(minutes),
                domaine,
                debut.isoformat(),
            ),
        )
    focus = ajouter_au_journal(date_session, minutes)
    return {"date": date_session, "minutes": minutes, "journal_focus_min": focus, "deja": False}


def courbe(jour: dt.date, jours: int) -> dict:
    """Minutes de concentration par jour (journal) sur `jours` jours finissant à `jour`.

    Un jour sans saisie vaut 0, comme dans `mesures` : ne pas travailler est une information.
    """
    entrees = {e["date_entry"]: e for e in journal_svc.historique(jours, jour)}
    debut = jour - dt.timedelta(days=jours - 1)
    points = []
    for i in range(jours):
        d = (debut + dt.timedelta(days=i)).isoformat()
        points.append({"date": d, "minutes": (entrees.get(d) or {}).get("focus_min") or 0})
    total = sum(p["minutes"] for p in points)
    return {
        "points": points,
        "total_min": total,
        "moyenne_min": round(total / jours, 1),
        "jours_actifs": sum(1 for p in points if p["minutes"]),
    }
