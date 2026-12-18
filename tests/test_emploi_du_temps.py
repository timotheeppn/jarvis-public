"""Emploi du temps (.ics) : cours répétés chaque semaine, évités par le planificateur."""

from __future__ import annotations

import datetime as dt

from src.services import emploi_du_temps as edt
from src.services import planificateur as pl

ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:AI09 (Cours)
DTSTART;TZID=Europe/Paris:20260907T080000
DTEND;TZID=Europe/Paris:20260907T100000
RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20261219T235959Z
EXDATE;TZID=Europe/Paris:20261102T080000
LOCATION:FA106
END:VEVENT
BEGIN:VEVENT
SUMMARY:AI03 (Cours)
DTSTART;TZID=Europe/Paris:20260908T080000
DTEND;TZID=Europe/Paris:20260908T120000
RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU
END:VEVENT
BEGIN:VEVENT
SUMMARY:Réunion unique
DTSTART;TZID=Europe/Paris:20261209T140000
DTEND;TZID=Europe/Paris:20261209T150000
END:VEVENT
END:VCALENDAR
"""


def ecrire(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_EDT", str(tmp_path))
    (tmp_path / "edt.ics").write_text(ICS)


def titres(jour):
    return [(e["titre"], e["debut"][11:], e["fin"][11:]) for e in edt.evenements_du_jour(jour)]


def test_cours_hebdomadaires_avec_fin_et_jours_retires(tmp_path, monkeypatch):
    ecrire(tmp_path, monkeypatch)
    assert titres(dt.date(2026, 12, 7)) == [("AI09 (Cours)", "08:00", "10:00")]  # lundi
    assert titres(dt.date(2026, 11, 2)) == []  # EXDATE
    assert titres(dt.date(2026, 12, 21)) == []  # après UNTIL (vacances)
    assert titres(dt.date(2026, 8, 31)) == []  # avant le début


def test_intervalle_et_evenement_unique(tmp_path, monkeypatch):
    ecrire(tmp_path, monkeypatch)
    assert titres(dt.date(2026, 9, 22)) == [("AI03 (Cours)", "08:00", "12:00")]  # 2 semaines après
    assert titres(dt.date(2026, 9, 15)) == []  # semaine sautée
    assert titres(dt.date(2026, 12, 9)) == [("Réunion unique", "14:00", "15:00")]
    assert titres(dt.date(2026, 12, 16)) == []


def test_sans_dossier_rien(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_EDT", str(tmp_path / "absent"))
    assert edt.evenements_du_jour(dt.date(2026, 12, 7)) == []


def test_le_planificateur_evite_les_cours(tmp_path, monkeypatch, conn):
    ecrire(tmp_path, monkeypatch)
    conn.execute("INSERT INTO taches (titre) VALUES ('Réviser ~1h')")
    lundi = dt.date(2026, 12, 7)
    plan = pl.planifier(conn, lundi, dt.datetime(2026, 12, 7, 7, 0), edt.evenements_du_jour(lundi))
    assert [(c["debut"], c["fin"]) for c in plan] == [("10:10", "11:10")]


def test_seances_modifiees_appliquees_a_la_lecture():
    lundi = dt.date(2026, 12, 7)
    cours = [{"uid": "a", "titre": "AI09", "lieu": "FA106", "journee": False,
              "debut": "2026-12-07T08:00", "fin": "2026-12-07T10:00", "origine": "2026-12-07 08:00"}]  # fmt: skip
    vers_mardi = {"uid": "a", "date_origine": "2026-12-07", "debut_origine": "08:00", "titre": "AI09",
                  "annule": 0, "date": "2026-12-08", "debut": "10:00", "fin": "12:00", "lieu": "FA200"}  # fmt: skip
    assert edt.appliquer(cours, lundi, [vers_mardi]) == []  # parti du lundi
    (mardi,) = edt.appliquer([], lundi + dt.timedelta(days=1), [vers_mardi])  # arrivé le mardi
    assert (mardi["debut"], mardi["fin"], mardi["lieu"]) == (
        "2026-12-08T10:00",
        "2026-12-08T12:00",
        "FA200",
    )
    assert mardi["origine"] == "2026-12-07 08:00"
    annule = {**vers_mardi, "annule": 1, "date": None}
    assert edt.appliquer(cours, lundi, [annule]) == []
    autre = {**vers_mardi, "uid": "b"}  # une autre séance : celle-ci reste
    assert edt.appliquer(cours, lundi, [autre]) == cours
