"""Minuteur Pomodoro de Jarvis (travail → pause → travail…).

L'état vit en base (`minuteur_etat`) : la fin de phase se calcule depuis l'heure de début
enregistrée, donc le minuteur ne dérive pas et survit à un rechargement. Seules les phases de
travail sont enregistrées, comme sessions de concentration (et ajoutées au journal).
La phase avance « à la lecture » : une séance de travail finie pendant que l'onglet dormait est
close à son heure de fin exacte.
"""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.services import concentration as conc

PAUSE_LONGUE_MIN = 15
SEANCES_AVANT_PAUSE_LONGUE = 4
BORNES_MIN = (1, 180)


class MinuteurImpossible(ValueError):
    """Action incohérente avec la phase courante (ex. reprendre sans pause) : 409 côté API."""

    pass


def _naif(t: dt.datetime) -> dt.datetime:
    """Heure locale sans fuseau ni microsecondes : même format que les colonnes en base."""
    return t.replace(tzinfo=None, microsecond=0)


def _lire(conn) -> dict:
    """Ligne unique de l'état du minuteur (id = 1, créée par la migration 019)."""
    return dict(conn.execute("SELECT * FROM minuteur_etat WHERE id = 1").fetchone())


def _ecrire(conn, **champs) -> None:
    """Met à jour l'état ; les noms de colonnes viennent du code, jamais de l'utilisateur."""
    cols = ", ".join(f"{c} = ?" for c in champs)
    conn.execute(f"UPDATE minuteur_etat SET {cols} WHERE id = 1", tuple(champs.values()))


def duree_pause_s(etat: dict) -> int:
    """Pause après la séance numéro `cycles` (déjà comptée)."""
    longue = (
        etat["pause_longue"]
        and etat["cycles"] > 0
        and etat["cycles"] % SEANCES_AVANT_PAUSE_LONGUE == 0
    )
    return (PAUSE_LONGUE_MIN if longue else etat["pause_min"]) * 60


def fin_phase(etat: dict) -> dt.datetime | None:
    """Heure de fin de la phase en cours, ou None si rien ne tourne (inactif, prêt, suspendu)."""
    if etat["phase"] not in ("travail", "pause") or not etat["debut_phase"]:
        return None
    return dt.datetime.fromisoformat(etat["debut_phase"]) + dt.timedelta(
        seconds=etat["duree_phase_s"]
    )


def avancer(maintenant: dt.datetime) -> list[str]:
    """Fait passer les phases échues (travail → pause → prêt). Renvoie les événements survenus."""
    maintenant = _naif(maintenant)
    evenements: list[str] = []
    while True:
        with db_session() as conn:
            etat = _lire(conn)
        fin = fin_phase(etat)
        if fin is None or maintenant < fin:
            return evenements
        if etat["phase"] == "travail":
            try:
                conc.arreter(fin)  # séance close à son heure de fin exacte
            except conc.ConcentrationImpossible:
                pass  # session déjà arrêtée ailleurs : on passe quand même en pause
            with db_session() as conn:
                cycles = etat["cycles"] + 1
                etat = {**etat, "cycles": cycles}
                _ecrire(
                    conn,
                    phase="pause",
                    cycles=cycles,
                    debut_phase=fin.isoformat(),
                    duree_phase_s=duree_pause_s(etat),
                )
            evenements.append("fin-travail")
        else:  # fin de pause : on attend l'utilisateur pour relancer
            with db_session() as conn:
                _ecrire(conn, phase="pret", debut_phase=None, duree_phase_s=None)
            evenements.append("fin-pause")
            return evenements


def etat(maintenant: dt.datetime) -> dict:
    """État complet du minuteur après avoir fait avancer les phases échues.

    `reste_s` est calculé à partir de l'heure de fin stockée, pas d'un compteur : c'est ce
    qui garantit l'absence de dérive. `evenements` dit à l'interface quoi annoncer (son,
    notification) : fin de travail, fin de pause.
    """
    evenements = avancer(maintenant)
    with db_session() as conn:
        e = _lire(conn)
    fin = fin_phase(e)
    reste = (
        max(int((fin - _naif(maintenant)).total_seconds()), 0)
        if fin
        else (e["reste_s"] if e["phase"] == "suspendu" else None)
    )
    return {
        "phase": e["phase"],
        "phase_suspendue": e["phase_suspendue"],
        "duree_phase_s": e["duree_phase_s"],
        "reste_s": reste,
        "fin_phase": fin.isoformat() if fin else None,
        "travail_min": e["travail_min"],
        "pause_min": e["pause_min"],
        "pause_longue": bool(e["pause_longue"]),
        "cycles": e["cycles"],
        "domaine": e["domaine"],
        "objectif_id": e["objectif_id"],
        "evenements": evenements,
    }


def _borne(valeur: int, nom: str) -> int:
    """Durée en minutes dans les bornes autorisées (1–180), sinon `MinuteurImpossible`."""
    if not BORNES_MIN[0] <= int(valeur) <= BORNES_MIN[1]:
        raise MinuteurImpossible(f"{nom} : entre {BORNES_MIN[0]} et {BORNES_MIN[1]} minutes.")
    return int(valeur)


def _lancer_travail(conn_etat: dict, maintenant: dt.datetime, duree_s: int) -> None:
    """Démarre la session de concentration et passe en phase « travail » pour `duree_s`."""
    conc.demarrer(maintenant, conn_etat["domaine"], conn_etat["objectif_id"])
    with db_session() as conn:
        _ecrire(
            conn,
            phase="travail",
            phase_suspendue=None,
            reste_s=None,
            debut_phase=_naif(maintenant).isoformat(),
            duree_phase_s=duree_s,
        )


def demarrer(
    maintenant: dt.datetime,
    travail_min: int,
    pause_min: int,
    pause_longue: bool,
    domaine: str | None,
    objectif_id: int | None,
) -> dict:
    """Lance une séance de travail (nouvelle série si le minuteur était inactif)."""
    avancer(maintenant)
    travail_min = _borne(travail_min, "Travail")
    pause_min = _borne(pause_min, "Pause")
    with db_session() as conn:
        e = _lire(conn)
        if e["phase"] in ("travail", "pause", "suspendu"):
            raise MinuteurImpossible("Le minuteur tourne déjà.")
        if conc._active(conn):
            raise MinuteurImpossible("Le chrono tourne déjà : arrête-le d'abord.")
        if (
            objectif_id is not None
            and not conn.execute("SELECT 1 FROM objectifs WHERE id = ?", (objectif_id,)).fetchone()
        ):
            raise MinuteurImpossible("Objectif introuvable.")
        _ecrire(
            conn,
            travail_min=travail_min,
            pause_min=pause_min,
            pause_longue=int(pause_longue),
            domaine=domaine,
            objectif_id=objectif_id,
            cycles=e["cycles"] if e["phase"] == "pret" else 0,
        )
        e = _lire(conn)
    try:
        _lancer_travail(e, maintenant, travail_min * 60)
    except conc.ConcentrationImpossible as exc:
        raise MinuteurImpossible(str(exc)) from exc
    return etat(maintenant)


def suspendre(maintenant: dt.datetime) -> dict:
    """Pause du minuteur : le temps restant est gardé ; une séance de travail est enregistrée."""
    avancer(maintenant)
    with db_session() as conn:
        e = _lire(conn)
    fin = fin_phase(e)
    if fin is None:
        raise MinuteurImpossible("Le minuteur ne tourne pas.")
    reste = max(int((fin - _naif(maintenant)).total_seconds()), 0)
    if e["phase"] == "travail":
        conc.arreter(maintenant)
    with db_session() as conn:
        _ecrire(
            conn,
            phase="suspendu",
            phase_suspendue=e["phase"],
            reste_s=reste,
            debut_phase=None,
        )
    return etat(maintenant)


def reprendre(maintenant: dt.datetime) -> dict:
    """Reprend une phase suspendue avec son temps restant.

    On recule fictivement le début de phase du temps déjà passé : `fin_phase` reste alors
    calculé par la même formule que pour une phase normale (un seul calcul, pas de cas
    particulier). Une phase de travail rouvre une nouvelle session de concentration.
    """
    with db_session() as conn:
        e = _lire(conn)
    if e["phase"] != "suspendu":
        raise MinuteurImpossible("Le minuteur n'est pas en pause.")
    # La phase reprend avec son temps restant : début fictif = maintenant - temps déjà passé.
    debut = _naif(maintenant) - dt.timedelta(seconds=e["duree_phase_s"] - e["reste_s"])
    if e["phase_suspendue"] == "travail":
        try:
            conc.demarrer(maintenant, e["domaine"], e["objectif_id"])
        except conc.ConcentrationImpossible as exc:
            raise MinuteurImpossible(str(exc)) from exc
    with db_session() as conn:
        _ecrire(
            conn,
            phase=e["phase_suspendue"],
            phase_suspendue=None,
            reste_s=None,
            debut_phase=debut.isoformat(),
        )
    return etat(maintenant)


def passer_pause(maintenant: dt.datetime) -> dict:
    """Saute la pause (en cours, suspendue ou finie) et lance la séance de travail suivante."""
    avancer(maintenant)
    with db_session() as conn:
        e = _lire(conn)
    en_pause = e["phase"] in ("pause", "pret") or (
        e["phase"] == "suspendu" and e["phase_suspendue"] == "pause"
    )
    if not en_pause:
        raise MinuteurImpossible("Pas de pause à passer.")
    try:
        _lancer_travail(e, maintenant, e["travail_min"] * 60)
    except conc.ConcentrationImpossible as exc:
        raise MinuteurImpossible(str(exc)) from exc
    return etat(maintenant)


def arreter(maintenant: dt.datetime) -> dict:
    """Arrête la série : la séance de travail en cours est enregistrée, le compteur repart à zéro."""
    avancer(maintenant)
    with db_session() as conn:
        e = _lire(conn)
    if e["phase"] == "travail":
        conc.arreter(maintenant)
    with db_session() as conn:
        _ecrire(
            conn,
            phase="inactif",
            phase_suspendue=None,
            debut_phase=None,
            duree_phase_s=None,
            reste_s=None,
            cycles=0,
        )
    return etat(maintenant)
