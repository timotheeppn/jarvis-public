"""API /api/v1 de la page Finances : revenus et frais fixes détaillés, en centimes entiers."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.services import budget

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "today_local", lambda: dt.date(2026, 12, 10))
    return TestClient(app)


def _cat(t, nom):
    return next(c for c in t["categories"] if c["nom"] == nom)


def test_categories_de_depart_et_mois_courant(client):
    t = client.get("/api/v1/finances", headers=H).json()
    assert t["mois"] == "2026-12" and t["jours_restants"] == 22
    assert [c["nom"] for c in t["categories"]][:3] == ["Logement", "Courses", "Transport"]
    assert t["depense_totale_centimes"] == 0 and t["epargne_centimes"] == 0


def test_revenus_et_frais_fixes_detailles_en_lignes(client):
    t = client.get("/api/v1/finances", headers=H).json()
    assert [x["nom"] for x in t["revenus_lignes"]] == ["Salaire", "Autres activités", "Aides"]
    salaire = t["revenus_lignes"][0]["id"]
    t = client.patch(
        f"/api/v1/finances/lignes/{salaire}", headers=H, json={"montant_centimes": 150000}
    ).json()
    t = client.post(
        "/api/v1/finances/lignes", headers=H, json={"nom": "APL", "montant_centimes": 20000}
    ).json()
    assert t["revenus_prevus_centimes"] == 170000
    # Courses : montant unique ; Logement : loyer + électricité, qui remplacent son montant unique
    courses, logement = _cat(t, "Courses")["id"], _cat(t, "Logement")["id"]
    client.patch(
        f"/api/v1/finances/categories/{courses}", headers=H, json={"plafond_centimes": 20000}
    )
    client.patch(
        f"/api/v1/finances/categories/{logement}", headers=H, json={"plafond_centimes": 99}
    )
    for nom, montant in (("Loyer", 45500), ("Électricité", 4000)):
        t = client.post(
            "/api/v1/finances/lignes",
            headers=H,
            json={"categorie_id": logement, "nom": nom, "montant_centimes": montant},
        ).json()
    assert _cat(t, "Logement")["total_centimes"] == 49500
    assert [x["nom"] for x in _cat(t, "Logement")["lignes"]] == ["Loyer", "Électricité"]
    assert t["frais_fixes_centimes"] == 69500
    loyer = _cat(t, "Logement")["lignes"][0]["id"]
    t = client.patch(
        f"/api/v1/finances/lignes/{loyer}", headers=H, json={"nom": "Loyer + charges"}
    ).json()
    assert _cat(t, "Logement")["lignes"][0]["nom"] == "Loyer + charges"
    t = client.delete(f"/api/v1/finances/lignes/{loyer}", headers=H).json()
    assert _cat(t, "Logement")["total_centimes"] == 4000
    assert client.delete(f"/api/v1/finances/lignes/{loyer}", headers=H).status_code == 404
    mauvais = {"categorie_id": 999, "nom": "X"}
    assert client.post("/api/v1/finances/lignes", headers=H, json=mauvais).status_code == 422
    # Revenus et dépenses du mois : lus à la banque (aucune banque ici)
    assert (t["revenus_centimes"], t["depense_totale_centimes"]) == (0, 0)


@pytest.mark.parametrize("montant", [-500, 12.5, "douze", 100_000_001])
def test_montant_refuse(client, montant):
    cat = client.get("/api/v1/finances", headers=H).json()["categories"][0]["id"]
    r = client.patch(
        f"/api/v1/finances/categories/{cat}", headers=H, json={"plafond_centimes": montant}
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
    assert client.get("/api/v1/finances?mois=2026-13", headers=H).status_code == 422
    salaire = client.get("/api/v1/finances", headers=H).json()["revenus_lignes"][0]["id"]
    negatif = client.patch(
        f"/api/v1/finances/lignes/{salaire}", headers=H, json={"montant_centimes": -1}
    )
    assert negatif.status_code == 422


def _op(i, compte, jour, centimes, libelle):
    return {
        "id": i,
        "compte_id": compte,
        "date_operation": f"2026-12-{jour:02d}",
        "montant_centimes": centimes,
        "libelle": libelle,
    }


def test_virements_entre_ses_comptes_ni_revenu_ni_depense():
    ops = [
        _op(1, 1, 7, -10000, "CARTE X1111 TRANSF 07/12 NEOBANQUE"),  # → néobanque
        _op(2, 2, 8, 10000, "Apple Pay Top-Up"),  # ← même somme, autre compte, lendemain
        _op(3, 1, 15, -30000, "VIR EUROPEEN EMIS POUR: M. ALEX MARTIN 15 12 REF: 1"),  # livret
        _op(4, 2, 16, 20000, "M. ALEX MARTIN · Courses Payment from M. Alex Martin"),
        _op(5, 1, 4, 15000, "VIREMENT RECU DE: MR MARTIN OU MME DURAND MOTIF: Alex REF: 9"),
        _op(6, 1, 9, -10400, "PRELEVEMENT DE: EDF clients ID: FR1 MOTIF: MARTIN ALEX"),
        _op(7, 1, 10, 200000, "VIR RECU DE: SOCIETE EXEMPLE MOTIF: SALAIRE"),
        _op(8, 1, 20, -10000, "CB BOULANGERIE"),  # même montant que 2, mais un achat
        _op(9, 1, 28, 10000, "VIR RECU DE: AMI MOTIF: resto"),  # …ou trop loin de 1
    ]
    internes = budget.virements_internes(ops, ["MARTIN Alex", "Compte joint"])
    assert internes == {1, 2, 3, 4}
    # sans titulaire connu, seule la paire de montants compte
    assert budget.virements_internes(ops, []) == {1, 2}
