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
