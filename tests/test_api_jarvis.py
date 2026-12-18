"""API /api/v1 de la nouvelle interface : jeton, journal, compagnon."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api import jarvis as api_jarvis
from src.api.main import app
from src.services import journal as svc

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(api_jarvis, "today_local", lambda: dt.date(2026, 12, 10))
    monkeypatch.setattr(api_jarvis, "now_local", lambda: dt.datetime(2026, 12, 10, 21, 0))
    return TestClient(app)


def test_jeton_obligatoire(client):
    assert client.get("/api/v1/aujourdhui").status_code == 401
    assert (
        client.get("/api/v1/aujourdhui", headers={"Authorization": "Bearer faux"}).status_code
        == 401
    )


def test_aujourdhui_vide(client):
    r = client.get("/api/v1/aujourdhui", headers=H).json()
    assert r["date"] == "2026-12-10" and r["journal"] is None
    assert r["progression"] == {"fait": 0, "total": 5}
    assert {m["code"] for m in r["messages"]} >= {"hier-incomplet", "soir-incomplet", "sport-aucun"}


def test_enregistrer_fusionne_et_garde_les_seances(client):
    client.put(
        "/api/v1/journal/2026-12-09", headers=H, json={"coucher": "23:30"}
    )  # la veille au soir
    r = client.put(
        "/api/v1/journal/2026-12-10",
        headers=H,
        json={
            "notions": "Graphes",
            "lever": "7h00",
            "seances": [{"categorie": "Plein air · vélo", "duree_min": 45}],
        },
    )
    assert r.status_code == 200 and r.json()["sommeil_min"] == 450
    r = client.put("/api/v1/journal/2026-12-10", headers=H, json={"poids_kg": 71.5})
    e = r.json()
    assert e["notions"] == "Graphes" and e["poids_kg"] == 71.5  # rien d'autre n'est effacé
    assert [s["categorie"] for s in e["seances"]] == ["Plein air · vélo"]
    page = client.get("/api/v1/aujourdhui?date=2026-12-10", headers=H).json()
    assert page["progression"] == {
        "fait": 2,
        "total": 5,
    }  # notions, lever (coucher : ce soir ; le poids n'est plus attendu chaque jour)


@pytest.mark.parametrize(
    "corps",
    [{"lever": "25:00"}, {"nlh_pct": 300}, {"seances": [{"categorie": "Natation"}]}],
)
def test_saisie_refusee(client, corps):
    r = client.put("/api/v1/journal/2026-12-10", headers=H, json=corps)
    assert r.status_code == 422
    assert svc.lire("2026-12-10") is None


def test_date_invalide(client):
    assert client.get("/api/v1/aujourdhui?date=demain", headers=H).status_code == 422


def test_discuter_niveau_1(client):
    r = client.post("/api/v1/compagnon/discuter", headers=H, json={"message": "Où j'en suis ?"})
    corps = r.json()
    assert r.status_code == 200 and corps["niveau"] == 1
    assert corps["reponse"].startswith("Je fonctionne pour l'instant sans IA")
    assert (
        client.post("/api/v1/compagnon/discuter", headers=H, json={"message": ""}).status_code
        == 422
    )


def test_config(client):
    r = client.get("/api/v1/config", headers=H).json()
    assert "Kiné" in r["categories_sport"] and "poids_kg" not in r["champs_attendus"]


def test_sommeil_saisi_apres_coup(client):
    """Les nuits du week-end notées le mardi ; un enregistrement du journal ne les efface pas."""
    r = client.put("/api/v1/sport/sommeil/2026-12-06", headers=H, json={"sommeil_min": 510})
    assert r.status_code == 200
    courbe = {p["date"]: p["sommeil_min"] for p in r.json()["courbe"]}
    assert courbe["2026-12-06"] == 510
    # Un autre champ du jour, puis le journal de la veille : la durée saisie reste.
    client.put("/api/v1/journal/2026-12-06", headers=H, json={"notions": "Graphes"})
    client.put("/api/v1/journal/2026-12-05", headers=H, json={"notions": "Arbres"})
    assert svc.lire("2026-12-06")["sommeil_min"] == 510
    # Des heures complètes reprennent la main sur la durée saisie.
    client.put("/api/v1/journal/2026-12-05", headers=H, json={"coucher": "23:00"})
    client.put("/api/v1/journal/2026-12-06", headers=H, json={"lever": "07:00"})
    assert svc.lire("2026-12-06")["sommeil_min"] == 480
    # Effacer, nuit à venir, durée peu plausible.
    client.put("/api/v1/sport/sommeil/2026-12-07", headers=H, json={"sommeil_min": 420})
    r = client.put("/api/v1/sport/sommeil/2026-12-07", headers=H, json={"sommeil_min": None})
    assert svc.lire("2026-12-07")["sommeil_min"] is None
    assert (
        client.put(
            "/api/v1/sport/sommeil/2026-12-11", headers=H, json={"sommeil_min": 420}
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/sport/sommeil/2026-12-07", headers=H, json={"sommeil_min": 5}
        ).status_code
        == 422
    )


def test_pesees_datees_y_compris_2025(client):
    """Pesées irrégulières à n'importe quelle date passée, sans toucher au reste du jour."""
    client.put("/api/v1/journal/2025-03-12", headers=H, json={"notions": "Graphes"})
    for date, kg in [("2025-03-12", 74.2), ("2025-06-01", 73.1), ("2026-12-09", 71.5)]:
        assert (
            client.put(f"/api/v1/sport/poids/{date}", headers=H, json={"poids_kg": kg}).status_code
            == 200
        )
    r = client.get("/api/v1/sport", headers=H).json()
    assert r["pesees"] == [
        {"date": "2026-12-09", "poids_kg": 71.5},
        {"date": "2025-06-01", "poids_kg": 73.1},
        {"date": "2025-03-12", "poids_kg": 74.2},
    ]
    assert svc.lire("2025-03-12")["notions"] == "Graphes"
    # Remplacer, supprimer, refuser.
    client.put("/api/v1/sport/poids/2025-06-01", headers=H, json={"poids_kg": 73.4})
    r = client.put("/api/v1/sport/poids/2025-03-12", headers=H, json={"poids_kg": None}).json()
    assert [p["poids_kg"] for p in r["pesees"]] == [71.5, 73.4]
    assert (
        client.put("/api/v1/sport/poids/2025-06-01", headers=H, json={"poids_kg": 724}).status_code
        == 422
    )
    assert (
        client.put("/api/v1/sport/poids/2026-12-11", headers=H, json={"poids_kg": 70}).status_code
        == 422
    )


def test_textes_trop_longs_refuses(client):
    """Chaque texte de l'API a une longueur maximale : 422, rien n'est écrit."""
    r = client.put("/api/v1/journal/2026-12-10", headers=H, json={"notions": "x" * 20_001})
    assert r.status_code == 422
    assert (
        client.put(
            "/api/v1/journal/2026-12-10", headers=H, json={"notions": "x" * 20_000}
        ).status_code
        == 200
    )
