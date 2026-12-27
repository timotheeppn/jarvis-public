"""Préparation automatique de la journée : plan du jour fait une fois, sans écraser la main de Tim."""

from __future__ import annotations

import datetime as dt

import pytest

from src.database.connection import db_session
from src.services import journee

MATIN = dt.datetime(2026, 12, 10, 6, 5)


@pytest.fixture
def taches(db, monkeypatch):
    # Pas d'emploi du temps ni d'agenda en test : un rendez-vous de 10 h à 11 h est simulé.
    monkeypatch.setattr(
        journee,
        "evenements_du_jour",
        lambda jour: (
            [{"titre": "Dentiste", "debut": f"{jour}T10:00", "fin": f"{jour}T11:00"}],
            None,
        ),
    )
    with db_session() as conn:
        for titre in ("DM MT90 ~2h", "Appeler le garage"):
            conn.execute(
                "INSERT INTO taches (titre, date_echeance) VALUES (?, '2026-12-10')", (titre,)
            )


def _plan():
    with db_session() as conn:
        return [
            dict(r)
            for r in conn.execute(
                "SELECT titre, debut, fin, statut FROM plan_creneaux WHERE date = '2026-12-10' ORDER BY debut"
            )
        ]


def test_journee_planifiee_le_matin_autour_des_rendez_vous(taches):
    n = journee.planifier_si_besoin(MATIN)
    plan = _plan()
    assert n == len(plan) == 3  # les 2 h du DM coupées autour du rendez-vous
    assert {p["titre"] for p in plan} == {"DM MT90 ~2h", "Appeler le garage"}
    assert plan[0]["debut"] == "08:00"  # début de journée, pas 6 h
    assert all(p["fin"] <= "09:50" or p["debut"] >= "11:10" for p in plan)  # rendez-vous évité


def test_pas_avant_6_h(taches):
    assert journee.planifier_si_besoin(dt.datetime(2026, 12, 10, 5, 50)) is None
    assert _plan() == []


def test_un_plan_existant_n_est_jamais_refait(taches):
    journee.planifier_si_besoin(MATIN)
    with db_session() as conn:  # Tim retire une session à la main
        conn.execute("UPDATE plan_creneaux SET statut = 'retire' WHERE titre = 'Appeler le garage'")
    assert journee.planifier_si_besoin(MATIN.replace(hour=9)) is None
    statuts = {p["titre"]: p["statut"] for p in _plan()}
    assert statuts == {"DM MT90 ~2h": "prevu", "Appeler le garage": "retire"}


# --- Agenda en panne et boucle de fond (tâche sans interface : ses pannes ne se voient pas) ---


class _DepotEnPanne:
    pass


def test_agenda_injoignable_les_cours_seuls_et_l_erreur(db, monkeypatch):
    from src.services import agenda as agenda_svc
    from src.services import emploi_du_temps

    cours = [{"titre": "MT90", "debut": "2026-12-10T08:00", "fin": "2026-12-10T10:00"}]
    monkeypatch.setattr(emploi_du_temps, "evenements_du_jour", lambda jour, conn: list(cours))
    monkeypatch.setattr(agenda_svc, "depot_agenda", lambda: _DepotEnPanne())

    def panne(depot, debut, fin):
        raise ConnectionError("Radicale éteint")

    monkeypatch.setattr(agenda_svc, "evenements_entre", panne)
    evenements, erreur = journee.evenements_du_jour(dt.date(2026, 12, 10))
    assert evenements == cours
    assert "Radicale éteint" in erreur


def test_sans_agenda_configure_les_cours_seuls_sans_erreur(db, monkeypatch):
    from src.services import agenda as agenda_svc
    from src.services import emploi_du_temps

    monkeypatch.setattr(emploi_du_temps, "evenements_du_jour", lambda jour, conn: [])
    monkeypatch.setattr(agenda_svc, "depot_agenda", lambda: None)
    assert journee.evenements_du_jour(dt.date(2026, 12, 10)) == ([], None)


def test_plan_fait_meme_si_l_agenda_est_en_panne(taches, monkeypatch):
    monkeypatch.setattr(journee, "evenements_du_jour", lambda jour: ([], "Radicale éteint"))
    assert journee.planifier_si_besoin(MATIN) == len(_plan()) > 0


def _lancer_boucle(monkeypatch, heures, *, revisions_en_panne=False):
    """Fait tourner la boucle sur une suite d'instants, un par tour, puis l'arrête.

    Renvoie les appels faits à chaque étape et le nombre d'appels à `apres`."""
    import threading

    from src.services import revisions

    instants = iter(heures)
    appels = {"revisions": [], "plan": [], "conflit": [], "apres": 0}
    fini = threading.Event()

    def maintenant():
        try:
            return next(instants)
        except StopIteration:
            journee.arreter()
            fini.set()
            return heures[-1]

    def creer(conn, jour):
        appels["revisions"].append(jour)
        if revisions_en_panne and len(appels["revisions"]) == 1:
            raise RuntimeError("base occupée")
        return 1

    def planifier(m):
        appels["plan"].append(m)
        return 2

    def conflit(jour, m):
        appels["conflit"].append(jour)

    def apres():
        appels["apres"] += 1

    monkeypatch.setenv("JARVIS_QUOTIDIEN", "1")
    monkeypatch.setattr(journee, "now_local", maintenant)
    monkeypatch.setattr(revisions, "creer_taches_du_jour", creer)
    monkeypatch.setattr(journee, "planifier_si_besoin", planifier)
    monkeypatch.setattr(journee, "replanifier_si_conflit", conflit)
    try:
        assert journee.demarrer(apres=apres, intervalle=0.001)
        assert fini.wait(5)
    finally:
        journee.arreter()
        # Sans l'attendre, la boucle finissait son tour dans le test suivant et lui volait ses instants.
        for fil in threading.enumerate():
            if fil.name == "journee":
                fil.join(5)
    return appels


def test_boucle_une_fois_par_jour_et_reprend_au_changement_de_date(db, monkeypatch):
    j1, j2 = dt.date(2026, 12, 10), dt.date(2026, 12, 11)
    heures = [
        dt.datetime(2026, 12, 10, 5, 0),  # trop tôt : ni révisions ni plan
        dt.datetime(2026, 12, 10, 6, 0),  # révisions et plan du jour
        dt.datetime(2026, 12, 10, 6, 10),  # déjà fait : rien de nouveau
        dt.datetime(2026, 12, 11, 7, 0),  # nouveau jour : tout recommence
    ]
    appels = _lancer_boucle(monkeypatch, heures)
    assert appels["revisions"] == [j1, j2]
    assert [m.date() for m in appels["plan"]] == [j1, j2]
    assert appels["plan"][0].hour == 6
    assert appels["conflit"][:4] == [j1, j1, j1, j2]  # R-CONFLIT vérifié à chaque tour
    assert appels["apres"] == 2  # l'agenda est prévenu quand quelque chose change


def test_boucle_reessaie_au_tour_suivant_apres_une_erreur(db, monkeypatch):
    heures = [dt.datetime(2026, 12, 10, 7, 0), dt.datetime(2026, 12, 10, 7, 10)]
    appels = _lancer_boucle(monkeypatch, heures, revisions_en_panne=True)
    jour = dt.date(2026, 12, 10)
    assert appels["revisions"][:2] == [jour, jour]  # la panne n'a pas marqué le jour comme fait
    assert len(appels["plan"]) == 1
