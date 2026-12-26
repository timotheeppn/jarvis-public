"""Cas limites : dates rares, changement d'heure, double appui, valeurs extrêmes.

Chaque test reproduit un bug trouvé par la recherche du 26/12/2026 (docs/cas-limites.md)."""

from __future__ import annotations

import datetime as dt
import threading

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.cerveau.analyse import trouver_date
from src.database.connection import db_session
from src.services import concentration, journal, minuteur, semaine
from src.services import emploi_du_temps as edt

JOUR = dt.date

# ─── Dates ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("texte", "ref", "attendu"),
    [
        ("rdv le 29 février", JOUR(2027, 1, 10), JOUR(2028, 2, 29)),
        ("rendre le 29/02", JOUR(2028, 2, 29), JOUR(2028, 2, 29)),
        ("rendre le 29/02", JOUR(2028, 3, 1), JOUR(2032, 2, 29)),
        ("rdv le 29 février", JOUR(2097, 1, 1), JOUR(2104, 2, 29)),  # 2100 n'est pas bissextile
        ("rendre le 31/04", JOUR(2027, 1, 1), None),
        ("1er janvier", JOUR(2026, 12, 31), JOUR(2027, 1, 1)),
        ("29/02/2027", JOUR(2026, 12, 26), None),
    ],
)
def test_date_du_29_fevrier_et_fins_de_mois(texte, ref, attendu):
    trouvee = trouver_date(texte, ref)
    assert (trouvee and trouvee[2]) == attendu


def test_revue_longue_un_dimanche_sur_deux_meme_apres_une_semaine_53():
    lundis = [JOUR(2026, 12, 21) + dt.timedelta(days=7 * i) for i in range(5)]
    assert [x.isocalendar().week for x in lundis] == [52, 53, 1, 2, 3]
    assert [semaine.revue_longue(x) for x in lundis] == [True, False, True, False, True]


# ─── Emploi du temps ─────────────────────────────────────────────────

DEBUT = "DTSTART;TZID=Europe/Paris:20270107T080000\nDTEND;TZID=Europe/Paris:20270107T100000\n"


def _seances(tmp_path, monkeypatch, *evenements) -> list[str]:
    """Débuts des cours de janvier et février 2027 (le premier est un jeudi)."""
    monkeypatch.setenv("JARVIS_EDT", str(tmp_path))
    corps = "".join(f"BEGIN:VEVENT\nUID:c1\nSUMMARY:Cours\n{e}\nEND:VEVENT\n" for e in evenements)
    (tmp_path / "edt.ics").write_text(f"BEGIN:VCALENDAR\n{corps}END:VCALENDAR\n")
    jours = [JOUR(2027, 1, 1) + dt.timedelta(days=i) for i in range(59)]
    return [c["debut"][5:] for j in jours for c in edt.evenements_du_jour(j)]


def test_cours_une_semaine_sur_deux_sur_deux_jours(tmp_path, monkeypatch):
    lus = _seances(tmp_path, monkeypatch, DEBUT + "RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,TH")
    assert lus[:4] == ["01-07T08:00", "01-18T08:00", "01-21T08:00", "02-01T08:00"]


def test_cours_repete_un_nombre_de_fois(tmp_path, monkeypatch):
    lus = _seances(tmp_path, monkeypatch, DEBUT + "RRULE:FREQ=WEEKLY;COUNT=3;BYDAY=MO,TH")
    assert lus == ["01-07T08:00", "01-11T08:00", "01-14T08:00"]


def test_intervalle_nul_lu_comme_chaque_semaine(tmp_path, monkeypatch):
    lus = _seances(tmp_path, monkeypatch, DEBUT + "RRULE:FREQ=WEEKLY;INTERVAL=0;COUNT=2")
    assert lus == ["01-07T08:00", "01-14T08:00"]


def test_seance_deplacee_ou_annulee_dans_le_calendrier(tmp_path, monkeypatch):
    lus = _seances(
        tmp_path,
        monkeypatch,
        DEBUT + "RRULE:FREQ=WEEKLY;COUNT=3",
        "RECURRENCE-ID;TZID=Europe/Paris:20270114T080000\n"
        "DTSTART;TZID=Europe/Paris:20270115T140000\nDTEND;TZID=Europe/Paris:20270115T160000",
        "RECURRENCE-ID;TZID=Europe/Paris:20270121T080000\nSTATUS:CANCELLED\n"
        "DTSTART;TZID=Europe/Paris:20270121T080000\nDTEND;TZID=Europe/Paris:20270121T100000",
    )
    assert lus == ["01-07T08:00", "01-15T14:00"]


# ─── Heures ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("debut", "fin", "minutes"),
    [
        ((2027, 3, 28, 1, 30), (2027, 3, 28, 3, 30), 60),  # 2 h → 3 h
        ((2027, 10, 31, 1, 30), (2027, 10, 31, 3, 30), 180),  # 3 h → 2 h
        ((2027, 10, 31, 2, 50), (2027, 10, 31, 2, 10), 20),  # la montre a reculé pendant la séance
        ((2027, 2, 28, 23, 50), (2027, 3, 1, 0, 20), 30),
    ],
)
def test_chrono_pendant_le_changement_d_heure(db, debut, fin, minutes):
    concentration.demarrer(dt.datetime(*debut), None, None)
    assert concentration.arreter(dt.datetime(*fin))["duree_min"] == minutes


@pytest.mark.parametrize(
    ("veille", "jour", "sommeil"),
    [("2027-03-27", "2027-03-28", 480), ("2027-10-30", "2027-10-31", 600)],
)
def test_nuit_du_changement_d_heure(db, veille, jour, sommeil):
    journal.enregistrer(veille, {"coucher": "23:00"})
    assert journal.enregistrer(jour, {"lever": "08:00"})["sommeil_min"] == sommeil


# ─── Double appui, plusieurs appareils ───────────────────────────────


def _ensemble(action, n=8) -> int:
    """Lance `action` n fois au même instant ; nombre de réussites."""
    depart, reussies = threading.Barrier(n), []

    def essayer():
        depart.wait()
        try:
            action()
            reussies.append(1)
        except (concentration.ConcentrationImpossible, minuteur.MinuteurImpossible):
            pass

    fils = [threading.Thread(target=essayer) for _ in range(n)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    return len(reussies)


def test_double_appui_sur_commencer_n_ouvre_qu_une_seance(db):
    for i in range(10):
        t = dt.datetime(2026, 12, 26, 10, i)
        assert _ensemble(lambda t=t: concentration.demarrer(t, None, None)) == 1
        with db_session() as conn:
            conn.execute("DELETE FROM focus_sessions")


def test_ajouts_simultanes_tous_comptes(db):
    t = dt.datetime(2026, 12, 26, 18, 0)
    assert _ensemble(lambda: concentration.ajouter_manuel(t, 30, None)) == 8
    assert journal.lire("2026-12-26")["focus_min"] == 8 * 30


# ─── Valeurs extrêmes ────────────────────────────────────────────────


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "jeton")
    return TestClient(app, headers={"Authorization": "Bearer jeton"})


@pytest.mark.parametrize(
    "chemin", ["aujourdhui?date=0001-01-01", "sport?date=0001-01-01", "projet-taches/" + "9" * 20]
)
def test_hors_limites_refuse_sans_panne(client, chemin):
    r = (
        client.patch(f"/api/v1/{chemin}", json={"fait": True})
        if "taches" in chemin
        else client.get(f"/api/v1/{chemin}")
    )
    assert r.status_code == 422 and "hors limites" in r.json()["detail"]


def test_minuteur_avec_un_objectif_supprime(client):
    r = client.post("/api/v1/minuteur/demarrer", json={"objectif_id": 999})
    assert r.status_code == 409 and r.json()["detail"] == "Objectif introuvable."


def test_nombre_infini_refuse(db):
    with pytest.raises(journal.SaisieInvalide, match="nombre attendu"):
        journal.enregistrer("2026-12-26", {"focus_min": "1e999"})
