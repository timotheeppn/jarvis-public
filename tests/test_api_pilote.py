"""API /api/v1 de la page Pilote : programmes, statut en un clic, étapes, liens, badge date limite."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api import jarvis as api_jarvis
from src.api.main import app

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(api_jarvis, "today_local", lambda: dt.date(2026, 12, 10))
    return TestClient(app)


def _programme(client, **kw):
    corps = {"nom": "Cadets Test", "pays": "France", "date_limite": "2026-12-20", **kw}
    r = client.post("/api/v1/pilote/programmes", headers=H, json=corps)
    assert r.status_code == 201
    return next(p for p in r.json()["programmes"] if p["nom"] == corps["nom"])


def test_tableau_reprend_l_existant(client):
    t = client.get("/api/v1/pilote", headers=H).json()
    assert "Candidature envoyée" in t["statuts"] and t["proche_j"] == 14
    assert {lien["titre"] for lien in t["liens"]} >= {"Pilotest"}
    assert t["programmes"]  # programmes cadets de la migration 016/017


def test_badge_date_limite_proche_meme_regle_que_le_compagnon(client):
    p = _programme(client)
    assert p["jours_restants"] == 10 and p["proche"] is True
    loin = _programme(client, nom="Loin", date_limite="2027-03-01")
    assert loin["proche"] is False
    r = client.patch(f"/api/v1/pilote/programmes/{p['id']}", headers=H, json={"statut": "Fermé"})
    p = next(x for x in r.json()["programmes"] if x["id"] == p["id"])
    assert (
        p["statut"] == "Fermé" and p["proche"] is False and p["pays"] == "France"
    )  # le reste est gardé


def test_statut_invalide_et_programme_inconnu(client):
    p = _programme(client)
    r = client.patch(
        f"/api/v1/pilote/programmes/{p['id']}", headers=H, json={"statut": "Peut-être"}
    )
    assert r.status_code == 422 and "Statut inconnu" in r.json()["detail"]
    assert (
        client.patch(
            "/api/v1/pilote/programmes/9999", headers=H, json={"statut": "Fermé"}
        ).status_code
        == 404
    )
    r = client.post(
        "/api/v1/pilote/programmes",
        headers=H,
        json={"nom": "X", "ouverture": "2027-01-10", "date_limite": "2027-01-01"},
    )
    assert r.status_code == 422


def test_etapes_programme_et_parcours(client):
    p = _programme(client)
    r = client.post(
        "/api/v1/pilote/etapes",
        headers=H,
        json={"titre": "Lettre de motivation", "programme_id": p["id"]},
    )
    etape = next(x for x in r.json()["programmes"] if x["id"] == p["id"])["etapes"][0]
    r = client.patch(f"/api/v1/pilote/etapes/{etape['id']}", headers=H, json={"fait": True})
    prog = next(x for x in r.json()["programmes"] if x["id"] == p["id"])
    assert prog["nb_faites"] == 1 and prog["etapes"][0]["fait"] == 1
    avant = len(client.get("/api/v1/pilote", headers=H).json()["parcours"])
    r = client.post(
        "/api/v1/pilote/etapes",
        headers=H,
        json={"titre": "Classe 1 (CEMPN)", "echeance": "2027-02-01"},
    )
    assert len(r.json()["parcours"]) == avant + 1
    assert client.delete(f"/api/v1/pilote/etapes/{etape['id']}", headers=H).status_code == 200
    assert client.delete(f"/api/v1/pilote/etapes/{etape['id']}", headers=H).status_code == 404
    assert (
        client.post(
            "/api/v1/pilote/etapes", headers=H, json={"titre": "X", "programme_id": 9999}
        ).status_code
        == 404
    )


def test_liens(client):
    r = client.post(
        "/api/v1/pilote/liens",
        headers=H,
        json={"titre": "ATPL théorique", "url": "https://exemple.fr", "categorie": "Préparation"},
    )
    lien = next(x for x in r.json()["liens"] if x["titre"] == "ATPL théorique")
    assert (
        client.post(
            "/api/v1/pilote/liens", headers=H, json={"titre": "X", "categorie": "Bof"}
        ).status_code
        == 422
    )
    assert client.delete(f"/api/v1/pilote/liens/{lien['id']}", headers=H).status_code == 200
    assert client.delete(f"/api/v1/pilote/liens/{lien['id']}", headers=H).status_code == 404
