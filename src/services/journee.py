"""Préparation automatique de la journée : séances de révision, puis plan du jour.

Toutes les 10 minutes (et au démarrage de l'API) :
- à partir de 6 h, le plan de révisions est recalculé d'après ce qui a été fait la veille, et les
  séances du jour deviennent des tâches (`revisions`) ;
- à partir de 6 h aussi, la journée est planifiée **une fois** si elle ne l'est pas encore : le
  planificateur place les tâches ouvertes entre les cours et les rendez-vous du Calendrier,
  comme le bouton « Planifier ma journée ». Un plan déjà fait ou retouché à la main (sessions
  prévues, retirées) n'est jamais refait ici ;
- à chaque tour, si un rendez-vous ajouté depuis chevauche une session à venir, le plan du jour
  est refait (règle R-CONFLIT, `replanifier_si_conflit`) ;
- la veille (`veille.py`) envoie les notifications du jour : rien noté, sommeil manquant, cibles ;
- si quelque chose a changé, l'agenda est prévenu (`apres`) : les sessions partent aussitôt dans
  le Calendrier.

Activé seulement si `JARVIS_QUOTIDIEN=1` (posé par scripts/jarvis-launch.sh) : tests et e2e n'y
touchent pas. Un jour où le PC reste éteint n'est pas rattrapé.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import threading

from src.core.tz import now_local
from src.database.connection import db_session
from src.services import agenda as agenda_svc
from src.services import emploi_du_temps, habitudes, planificateur, revisions, veille

log = logging.getLogger(__name__)

HEURE_PLAN = 6  # pas avant : la nuit, on attend que la journée commence

_arret = threading.Event()


def evenements_du_jour(jour: dt.date) -> tuple[list[dict], str | None]:
    """Cours de l'emploi du temps et rendez-vous de l'agenda ce jour-là ; agenda absent ou
    injoignable : les cours seuls (et l'erreur)."""
    with db_session() as conn:
        cours = emploi_du_temps.evenements_du_jour(jour, conn)
    depot = agenda_svc.depot_agenda()
    if depot is None:
        return cours, None
    try:
        return cours + agenda_svc.evenements_entre(depot, jour, jour), None
    except Exception as exc:  # serveur éteint : on planifie sans les rendez-vous du Calendrier
        return cours, str(exc)


def planifier_si_besoin(maintenant: dt.datetime) -> int | None:
    """Planifie la journée de `maintenant` si aucune session n'existe encore pour ce jour.

    Renvoie le nombre de sessions placées, ou None si la journée avait déjà un plan (même
    entièrement retiré à la main) ou s'il est trop tôt.
    """
    if maintenant.hour < HEURE_PLAN:
        return None
    jour = maintenant.date()
    with db_session() as conn:
        if conn.execute(
            "SELECT 1 FROM plan_creneaux WHERE date = ? LIMIT 1", (jour.isoformat(),)
        ).fetchone():
            return None
    evenements, erreur = evenements_du_jour(jour)
    if erreur:
        log.warning("Plan du jour : Calendrier illisible, rendez-vous ignorés (%s)", erreur)
    with db_session() as conn:
        n = len(planificateur.planifier(conn, jour, maintenant.replace(tzinfo=None), evenements))
    log.info("Plan du jour : %d session(s) placée(s) pour le %s", n, jour)
    return n


def replanifier_si_conflit(jour: dt.date, maintenant: dt.datetime) -> int | None:
    """Règle R-CONFLIT : si une session à venir du plan de `jour` chevauche un rendez-vous
    (ajouté après le plan : note validée, Calendrier, iPhone), refait le plan de ce jour.

    Renvoie le nombre de sessions placées, ou None si rien n'était à refaire (pas de plan, pas
    de conflit, jour passé)."""
    maintenant = maintenant.replace(tzinfo=None)
    if jour < maintenant.date():
        return None
    with db_session() as conn:
        if not conn.execute(
            "SELECT 1 FROM plan_creneaux WHERE date = ? AND statut = 'prevu' LIMIT 1",
            (jour.isoformat(),),
        ).fetchone():
            return None
    evenements, _ = evenements_du_jour(jour)
    with db_session() as conn:
        if not planificateur.en_conflit(conn, jour, maintenant, evenements):
            return None
        n = len(planificateur.planifier(conn, jour, maintenant, evenements))
    log.info("Plan du %s refait : un rendez-vous chevauchait une session (R-CONFLIT)", jour)
    return n


def demarrer(apres=None, intervalle: float = 600) -> bool:
    """Lance la boucle quotidienne en tâche de fond. False si ce n'est pas activé."""
    if os.environ.get("JARVIS_QUOTIDIEN") != "1":
        return False
    _arret.clear()

    def boucle() -> None:
        revisions_faites = None  # dernier jour traité, pour chaque étape
        plan_fait = None
        while not _arret.is_set():
            maintenant = now_local()
            jour = maintenant.date()
            change = False
            try:
                if jour != revisions_faites and maintenant.hour >= HEURE_PLAN:
                    with db_session() as conn:
                        n = revisions.creer_taches_du_jour(conn, jour)
                        habitudes.proposer(conn, jour)
                    revisions_faites = jour
                    if n:
                        log.info("Révisions : %d séance(s) créée(s) pour le %s", n, jour)
                        change = True
                # Après les révisions : les séances du jour font partie du plan.
                if jour != plan_fait and maintenant.hour >= HEURE_PLAN:
                    change = bool(planifier_si_besoin(maintenant)) or change
                    plan_fait = jour
                # R-CONFLIT : un rendez-vous ajouté depuis (iPhone, Calendrier) refait le plan
                change = replanifier_si_conflit(jour, maintenant) is not None or change
            except Exception:  # base occupée, agenda en panne… : on réessaie au tour suivant
                log.exception("Préparation de la journée impossible")
            try:
                with db_session() as conn:
                    if envoyes := veille.passer(conn, maintenant):
                        log.info("Veille : %s", ", ".join(envoyes))
            except Exception:
                log.exception("Veille impossible")
            if change and apres:
                apres()
            _arret.wait(intervalle)

    threading.Thread(target=boucle, name="journee", daemon=True).start()
    return True


def arreter() -> None:
    _arret.set()
