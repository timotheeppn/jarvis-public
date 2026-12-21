"""Méthode de la semaine : mode, priorités, compteurs, revue du dimanche et Pilotest."""

from __future__ import annotations

import datetime as dt
import sqlite3

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.services import semaine

H = {"Authorization": "Bearer secret"}
MERCREDI = dt.date(2026, 12, 9)
DIMANCHE = dt.date(2026, 12, 13)


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr("src.api.routes.commun.today_local", lambda: MERCREDI)
    return TestClient(app)


def test_compteurs_face_aux_cibles_du_mode():
    c = {
        x["code"]: x
        for x in semaine.compteurs("plan_b", {"seances": 3, "sommeil": 470, "revision": 0})
    }
    assert c["seances"]["atteint"] and c["seances"]["cible"] == 3
    assert not c["sommeil"]["atteint"] and c["sommeil"]["cible_texte"] == "8 h"
    assert c["projets"]["cible"] is None and c["projets"]["cible_texte"] == "1 créneau"
    assert c["pilotest"]["valeur"] is None and not c["pilotest"]["atteint"]
    nominal = {x["code"]: x for x in semaine.compteurs("nominal", {})}
    assert nominal["seances"]["cible_texte"] == "5 (2 piscine, 3 muscu)"
    survie = {x["code"]: x for x in semaine.compteurs("survie", {})}
    assert (
        survie["seances"]["cible"] is None
        and survie["seances"]["cible_texte"] == "Marche, étirements"
    )


def test_revue_longue_un_dimanche_sur_deux():
    assert semaine.revue_longue(dt.date(2026, 12, 14)) != semaine.revue_longue(
        dt.date(2026, 12, 21)
    )


def test_compteurs_lus_depuis_lundi(db):
    with sqlite3.connect(db) as c:
        c.execute(
            "INSERT INTO journal_quotidien (date_entry, sommeil_min) VALUES ('2026-12-07', 480), ('2026-12-08', 420), ('2026-12-06', 100)"
        )
        c.executemany(
            "INSERT INTO journal_seances (date_entry, categorie) VALUES (?, ?)",
            [
                ("2026-12-07", "Piscine"),
                ("2026-12-08", "Kiné"),
                ("2026-12-09", "Salle de musculation"),
            ],
        )
        c.execute(
            "INSERT INTO focus_sessions (date_session, heure_debut, duree_min, source, domaine) "
            "VALUES ('2026-12-08', '10:00', 90, 'manual', 'ecole'), ('2026-12-08', '21:00', 30, 'manual', 'projet-perso')"
        )
    semaine.ajouter_pilotest("2026-12-09", 40, 72.5, None)
    valeurs = {x["code"]: x["valeur"] for x in semaine.etat(MERCREDI)["compteurs"]}
    assert valeurs == {"sommeil": 450, "seances": 2, "pilotest": 1, "revision": 90, "projets": 30}


def test_mode_et_priorites(client):
    e = client.get("/api/v1/semaine", headers=H).json()
    assert e["semaine"] == "2026-12-07" and e["mode"] == "nominal" and not e["revue"]["due"]
    r = client.put(
        "/api/v1/semaine/2026-12-07",
        json={"mode": "degrade", "priorites": ["Réviser l'IA", " ", "Pilotest"]},
        headers=H,
    )
    assert r.status_code == 200
    assert r.json()["mode"] == "degrade"
    assert [p["texte"] for p in r.json()["priorites"]] == ["Réviser l'IA", "", "Pilotest"]
    r = client.put("/api/v1/semaine/2026-12-07", json={"faits": [True, False, False]}, headers=H)
    assert [p["fait"] for p in r.json()["priorites"]] == [True, False, False]
    assert r.json()["mode"] == "degrade"


@pytest.mark.parametrize(
    ("chemin", "corps"),
    [
        ("/api/v1/semaine/2026-12-08", {"mode": "nominal"}),  # pas un lundi
        ("/api/v1/semaine/2026-12-07", {"mode": "turbo"}),
        ("/api/v1/semaine/2026-12-07", {"priorites": ["a", "b"]}),
    ],
)
def test_saisies_refusees(client, chemin, corps):
    assert client.put(chemin, json=corps, headers=H).status_code == 422


def test_revue_du_dimanche(client, monkeypatch):
    monkeypatch.setattr("src.api.routes.commun.today_local", lambda: DIMANCHE)
    client.put("/api/v1/semaine/2026-12-07", json={"mode": "plan_b"}, headers=H)
    e = client.get("/api/v1/semaine", headers=H).json()
    assert e["revue"] == {
        **e["revue"],
        "semaine": "2026-12-14",
        "due": True,
        "faite": False,
        "mode": "plan_b",
    }
    client.put(
        "/api/v1/semaine/2026-12-14",
        json={"mode": "degrade", "priorites": ["Examens", "", ""]},
        headers=H,
    )
    e = client.post("/api/v1/semaine/2026-12-14/revue", headers=H).json()
    assert e["revue"]["faite"] and not e["revue"]["due"] and e["revue"]["mode"] == "degrade"
    assert e["mode"] == "plan_b"  # la semaine en cours garde son mode
    assert (
        e["revue"]["bilan"]["semaine"] == "2026-12-07" and e["revue"]["bilan"]["mode"] == "plan_b"
    )


def test_revue_oubliee_se_rattrape_le_lundi(client, monkeypatch):
    monkeypatch.setattr("src.api.routes.commun.today_local", lambda: dt.date(2026, 12, 14))
    r = client.get("/api/v1/semaine", headers=H).json()["revue"]
    assert r["semaine"] == "2026-12-14" and r["due"] and r["bilan"]["semaine"] == "2026-12-07"


def test_semaine_sans_choix_reprend_le_mode_precedent(client):
    client.put("/api/v1/semaine/2026-11-30", json={"mode": "survie"}, headers=H)
    assert client.get("/api/v1/semaine", headers=H).json()["mode"] == "survie"
    client.put("/api/v1/semaine/2026-12-07", json={"faits": [False, True, False]}, headers=H)
    client.put("/api/v1/semaine/2026-11-30", json={"mode": "nominal"}, headers=H)
    assert (
        client.get("/api/v1/semaine", headers=H).json()["mode"] == "survie"
    )  # figé à la 1re écriture


def test_pilotest(client):
    for date, score in (("2026-12-01", 60), ("2026-12-08", 75.5)):
        assert (
            client.post(
                "/api/v1/pilotest", json={"date": date, "duree_min": 30, "score": score}, headers=H
            ).status_code
            == 201
        )
    p = client.get("/api/v1/pilotest", headers=H).json()
    assert [s["date"] for s in p["sessions"]] == ["2026-12-08", "2026-12-01"]
    assert [s["score"] for s in p["scores"]] == [60, 75.5]
    for corps in (
        {"date": "hier"},
        {"date": "2026-12-08", "score": 140},
        {"date": "2026-12-08", "duree_min": 0},
    ):
        assert client.post("/api/v1/pilotest", json=corps, headers=H).status_code == 422
    sid = p["sessions"][0]["id"]
    assert client.delete(f"/api/v1/pilotest/{sid}", headers=H).status_code == 200
    assert client.delete(f"/api/v1/pilotest/{sid}", headers=H).status_code == 404
