"""API /api/v1 de la page Finances : budget en centimes entiers, dépenses, reste, épargne."""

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


def _cat(t, nom):
    return next(c for c in t["categories"] if c["nom"] == nom)


def test_categories_de_depart_et_mois_courant(client):
    t = client.get("/api/v1/finances", headers=H).json()
    assert t["mois"] == "2026-12" and t["jours_restants"] == 22
    assert [c["nom"] for c in t["categories"]][:3] == ["Logement", "Courses", "Transport"]
    assert t["depense_totale_centimes"] == 0 and t["epargne_centimes"] == 0


def test_depenses_reste_par_categorie_et_epargne_en_centimes(client):
    courses = _cat(client.get("/api/v1/finances", headers=H).json(), "Courses")
    client.patch(
        f"/api/v1/finances/categories/{courses['id']}", headers=H, json={"plafond_centimes": 30000}
    )
    client.put(
        "/api/v1/finances/mois/2026-12",
        headers=H,
        json={"revenus_centimes": 150000, "objectif_epargne_centimes": 40000},
    )
    for montant in (1999, 2001, 10):  # 19,99 + 20,01 + 0,10 : pas d'arrondi flottant
        r = client.post(
            "/api/v1/finances/depenses",
            headers=H,
            json={"montant_centimes": montant, "categorie_id": courses["id"], "libelle": "Marché"},
        )
        assert r.status_code == 201
    t = r.json()
    c = _cat(t, "Courses")
    assert c["depense_centimes"] == 4010 and c["reste_centimes"] == 25990
    assert t["depense_totale_centimes"] == 4010 and t["epargne_centimes"] == 150000 - 4010
    assert t["objectif_epargne_centimes"] == 40000 and len(t["depenses"]) == 3
    # Dépassement : le reste devient négatif
    client.post(
        "/api/v1/finances/depenses",
        headers=H,
        json={"montant_centimes": 30000, "categorie_id": courses["id"]},
    )
    assert (
        _cat(client.get("/api/v1/finances", headers=H).json(), "Courses")["reste_centimes"] == -4010
    )


def test_mois_isoles_et_suppression(client):
    cat = _cat(client.get("/api/v1/finances", headers=H).json(), "Sorties")["id"]
    r = client.post(
        "/api/v1/finances/depenses",
        headers=H,
        json={"date": "2026-11-28", "montant_centimes": 2500, "categorie_id": cat},
    )
    assert r.json()["mois"] == "2026-11" and r.json()["depense_totale_centimes"] == 2500
    assert client.get("/api/v1/finances", headers=H).json()["depense_totale_centimes"] == 0
    did = r.json()["depenses"][0]["id"]
    r = client.delete(f"/api/v1/finances/depenses/{did}?mois=2026-11", headers=H)
    assert r.json()["depenses"] == []
    assert client.delete(f"/api/v1/finances/depenses/{did}", headers=H).status_code == 404


@pytest.mark.parametrize("montant", [0, -500, 12.5, "douze", 100_000_001])
def test_montant_refuse(client, montant):
    cat = client.get("/api/v1/finances", headers=H).json()["categories"][0]["id"]
    r = client.post(
        "/api/v1/finances/depenses",
        headers=H,
        json={"montant_centimes": montant, "categorie_id": cat},
    )
    assert r.status_code == 422


def test_categories_ajout_masquage_et_erreurs(client):
    r = client.post(
        "/api/v1/finances/categories", headers=H, json={"nom": "Cadeaux", "plafond_centimes": 5000}
    )
    c = _cat(r.json(), "Cadeaux")
    assert c["plafond_centimes"] == 5000
    assert (
        client.post("/api/v1/finances/categories", headers=H, json={"nom": "Cadeaux"}).status_code
        == 422
    )
    r = client.patch(f"/api/v1/finances/categories/{c['id']}", headers=H, json={"actif": False})
    assert "Cadeaux" not in [x["nom"] for x in r.json()["categories"]]
    r = client.post(
        "/api/v1/finances/categories", headers=H, json={"nom": "Cadeaux", "plafond_centimes": 100}
    )
    assert _cat(r.json(), "Cadeaux")["plafond_centimes"] == 100  # réactivée
    assert (
        client.patch(
            "/api/v1/finances/categories/999", headers=H, json={"actif": False}
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/finances/depenses",
            headers=H,
            json={"montant_centimes": 100, "categorie_id": 999},
        ).status_code
        == 422
    )
    assert client.get("/api/v1/finances?mois=2026-13", headers=H).status_code == 422
    assert (
        client.put(
            "/api/v1/finances/mois/2026-12", headers=H, json={"revenus_centimes": -1}
        ).status_code
        == 422
    )
