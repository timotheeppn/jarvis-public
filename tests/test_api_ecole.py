"""API /api/v1 de la page École : cours, devoirs et examens (tâches), notions du journal."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api import jarvis as api_jarvis
from src.api.main import app
from src.jarvis import compagnon, donnees
from src.services import journal as journal_svc

H = {"Authorization": "Bearer secret"}
JOUR = dt.date(2026, 12, 10)


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(api_jarvis, "today_local", lambda: JOUR)
    return TestClient(app)


def _cours(client, code="mt01", semestre="A26"):
    r = client.post(
        "/api/v1/ecole/cours",
        headers=H,
        json={"code": code, "intitule": "Analyse", "semestre": semestre},
    )
    assert r.status_code == 201
    return next(c for c in r.json()["cours"] if c["code"] == code.upper())


def test_cours_ajout_et_doublon(client):
    c = _cours(client)
    assert c["code"] == "MT01" and c["en_cours"] == 1
    r = client.post(
        "/api/v1/ecole/cours", headers=H, json={"code": "MT01", "intitule": "X", "semestre": "A26"}
    )
    assert r.status_code == 422 and "existe déjà" in r.json()["detail"]
    r = client.patch(
        f"/api/v1/ecole/cours/{c['id']}", headers=H, json={"en_cours": False, "note": "A"}
    )
    c = r.json()["cours"][0]
    assert c["en_cours"] == 0 and c["note"] == "A"
    assert client.patch("/api/v1/ecole/cours/999", headers=H, json={"note": "B"}).status_code == 404


def test_devoir_alimente_les_taches_du_jour_du_compagnon(client):
    c = _cours(client)
    r = client.post(
        "/api/v1/ecole/travaux",
        headers=H,
        json={
            "genre": "devoir",
            "titre": "TD 3",
            "date_echeance": "2026-12-10",
            "cours_id": c["id"],
        },
    )
    d = r.json()["devoirs"][0]
    assert d["titre"] == "TD 3" and d["cours_code"] == "MT01" and d["jours_restants"] == 0
    msgs = compagnon.messages(donnees.charger(JOUR), dt.datetime(2026, 12, 10, 9))
    assert any(m.code == "taches-du-jour" for m in msgs)
    client.patch(f"/api/v1/ecole/travaux/{d['id']}", headers=H, json={"fait": True})
    msgs = compagnon.messages(donnees.charger(JOUR), dt.datetime(2026, 12, 10, 9))
    assert not any(m.code == "taches-du-jour" for m in msgs)


def test_examen_avec_note(client):
    r = client.post(
        "/api/v1/ecole/travaux",
        headers=H,
        json={"genre": "examen", "titre": "Médian MT01", "date_echeance": "2026-12-15"},
    )
    e = r.json()["examens"][0]
    assert e["jours_restants"] == 5 and e["note_obtenue"] is None
    r = client.patch(
        f"/api/v1/ecole/travaux/{e['id']}", headers=H, json={"fait": True, "note_obtenue": "15/20"}
    )
    e = r.json()["examens"][0]
    assert e["statut"] == "fait" and e["note_obtenue"] == "15/20"
    assert client.delete(f"/api/v1/ecole/travaux/{e['id']}", headers=H).json()["examens"] == []
    assert (
        client.delete(f"/api/v1/ecole/travaux/{e['id']}", headers=H).status_code == 200
    )  # déjà annulé : sans effet


@pytest.mark.parametrize(
    "corps, message",
    [
        ({"genre": "partiel", "titre": "X", "date_echeance": "2026-12-15"}, "Type inconnu"),
        ({"genre": "devoir", "titre": "X", "date_echeance": "15/12"}, "Date invalide"),
        (
            {"genre": "devoir", "titre": "X", "date_echeance": "2026-12-15", "cours_id": 999},
            "Cours introuvable",
        ),
    ],
)
def test_travail_invalide(client, corps, message):
    r = client.post("/api/v1/ecole/travaux", headers=H, json=corps)
    assert r.status_code == 422 and message in r.json()["detail"]


def test_notions_reprises_du_journal(client):
    journal_svc.enregistrer("2026-12-08", {"notions": "Graphes orientés"})
    journal_svc.enregistrer("2026-12-09", {"poids_kg": 72})
    r = client.get("/api/v1/ecole", headers=H).json()
    assert r["notions"] == [{"date": "2026-12-08", "notions": "Graphes orientés"}]


def test_taches_ordinaires_hors_de_la_page_ecole(client):
    oid = client.post(
        "/api/v1/objectifs", headers=H, json={"titre": "X", "domaine": "sport"}
    ).json()["id"]
    client.post(f"/api/v1/objectifs/{oid}/taches", headers=H, json={"titre": "Courir"})
    r = client.get("/api/v1/ecole", headers=H).json()
    assert r["devoirs"] == [] and r["examens"] == []
    t = client.get(f"/api/v1/objectifs/{oid}/taches", headers=H).json()["taches"][0]
    assert (
        client.patch(f"/api/v1/ecole/travaux/{t['id']}", headers=H, json={"fait": True}).status_code
        == 404
    )
