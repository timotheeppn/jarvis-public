"""API /api/v1/bilan : séries par jour, totaux, comparaison, objectifs et budget."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.services import journal as journal_svc

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "today_local", lambda: dt.date(2026, 12, 10))
    return TestClient(app)


def test_bilan_semaine(client):
    journal_svc.enregistrer("2026-12-07", {"coucher": "23:00"})  # nuit du 7 au 8
    journal_svc.enregistrer(
        "2026-12-08",
        {"focus_min": 90, "lever": "07:00", "poids_kg": 72.0},
        [{"categorie": "Piscine", "duree_min": 40}, {"categorie": "Kiné", "duree_min": 30}],
    )
    journal_svc.enregistrer("2026-12-10", {"focus_min": 30, "poids_kg": 71.6})
    journal_svc.enregistrer("2026-12-02", {"focus_min": 60})  # semaine précédente
    r = client.get("/api/v1/bilan", headers=H).json()
    assert (r["debut"], r["fin"], len(r["serie"])) == ("2026-12-04", "2026-12-10", 7)
    t = r["totaux"]
    assert t["focus_min"] == 120 and t["sport_min"] == 40 and t["jours_sport"] == 1  # kiné à part
    assert t["sommeil_moy_min"] == 480 and (t["poids_debut"], t["poids_fin"]) == (72.0, 71.6)
    assert r["precedent"]["focus_min"] == 60


def test_bilan_mois_objectifs_et_budget(client):
    oid = client.post(
        "/api/v1/objectifs", headers=H, json={"titre": "PPL", "domaine": "pilote"}
    ).json()["id"]
    t1 = client.post(f"/api/v1/objectifs/{oid}/taches", headers=H, json={"titre": "A"}).json()
    client.post(f"/api/v1/objectifs/{oid}/taches", headers=H, json={"titre": "B"})
    client.patch(f"/api/v1/taches/{t1['id']}", headers=H, json={"fait": True})
    client.post(
        "/api/v1/finances/epargne/projets",
        headers=H,
        json={"nom": "Permis moto", "cible_centimes": 120000},
    )
    r = client.get("/api/v1/bilan?periode=mois", headers=H).json()
    assert len(r["serie"]) == 30 and r["debut"] == "2026-11-11"
    assert r["objectifs"]["actifs"] == 1 and r["objectifs"]["avancement_moyen"] == 0.5
    assert r["budget"]["depense_totale_centimes"] == 0  # aucune banque reliée
    assert r["budget"]["projets"] == [
        {
            "nom": "Permis moto",
            "cible_centimes": 120000,
            "mis_de_cote_centimes": 0,
            "atteint_le": None,
        }
    ]  # sans revenus, pas de date estimée


def test_periode_inconnue(client):
    assert client.get("/api/v1/bilan?periode=annee", headers=H).status_code == 422
