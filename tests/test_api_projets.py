"""API /api/v1 de la page Projet perso : NLH (journal), liens rapides, notes, autres projets."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api import jarvis as api_jarvis
from src.api.main import app
from src.services import journal as journal_svc

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(api_jarvis, "today_local", lambda: dt.date(2026, 12, 10))
    monkeypatch.setattr(api_jarvis, "now_local", lambda: dt.datetime(2026, 12, 10, 12, 0))
    return TestClient(app)


def test_liens_nlh_remplis_par_la_migration(client):
    liens = client.get("/api/v1/projets", headers=H).json()["nlh"]["liens"]
    urls = [lien["url"] for lien in liens]
    assert urls == [
        "https://mail.example.com",
        "https://hebergeur.example.com",
        "https://admin.example.com",
        "https://example.com",
        "https://notes.example.com",
    ]


def test_modifier_ajouter_supprimer_un_lien(client):
    messagerie = client.get("/api/v1/projets", headers=H).json()["nlh"]["liens"][0]
    r = client.patch(
        f"/api/v1/projet-liens/{messagerie['id']}",
        headers=H,
        json={"url": "https://mail.example.org"},
    )
    assert r.status_code == 200 and r.json()["nlh"]["liens"][0]["url"] == "https://mail.example.org"
    assert r.json()["nlh"]["liens"][0]["titre"] == "Messagerie"  # le libellé est gardé

    r = client.post(
        "/api/v1/projets/nlh/liens",
        headers=H,
        json={"titre": "Stripe", "url": "https://dashboard.stripe.com"},
    )
    assert r.status_code == 201 and r.json()["nlh"]["liens"][-1]["titre"] == "Stripe"
    lid = r.json()["nlh"]["liens"][-1]["id"]
    assert client.delete(f"/api/v1/projet-liens/{lid}", headers=H).status_code == 200
    assert client.delete(f"/api/v1/projet-liens/{lid}", headers=H).status_code == 404


@pytest.mark.parametrize("url", ["http://example.com", "example.com", "https://", "https://a b.fr"])
def test_url_doit_commencer_par_https(client, url):
    r = client.post("/api/v1/projets/nlh/liens", headers=H, json={"titre": "X", "url": url})
    assert r.status_code == 422 and "https://" in r.json()["detail"]


def test_nlh_du_jour_va_dans_le_journal_avec_historique(client):
    journal_svc.enregistrer("2026-12-05", {"nlh_pct": 40, "notions": "Graphes"})
    r = client.put(
        "/api/v1/projets/nlh/jour",
        headers=H,
        json={"nlh_avancement": "Fiches produit", "nlh_pct": 45},
    )
    nlh = r.json()["nlh"]
    assert (
        nlh["avancement_jour"] == "Fiches produit"
        and nlh["pct_jour"] == 45
        and nlh["pct_actuel"] == 45
    )
    assert [(h["date"], h["pct"]) for h in nlh["historique"]] == [
        ("2026-12-05", 40),
        ("2026-12-10", 45),
    ]
    assert journal_svc.lire("2026-12-05")["notions"] == "Graphes"
    assert (
        client.put("/api/v1/projets/nlh/jour", headers=H, json={"nlh_pct": 140}).status_code == 422
    )


def test_notes_datees(client):
    r = client.post(
        "/api/v1/projets/nlh/notes",
        headers=H,
        json={"texte": "Appel fournisseur", "date": "2026-12-08"},
    )
    client.post("/api/v1/projets/nlh/notes", headers=H, json={"texte": "Nouvelle collection"})
    notes = r.json()["nlh"]["notes"]
    assert notes[0]["date_note"] == "2026-12-08"
    notes = client.get("/api/v1/projets", headers=H).json()["nlh"]["notes"]
    assert [n["date_note"] for n in notes] == ["2026-12-10", "2026-12-08"]  # plus récente d'abord
    assert client.delete(f"/api/v1/projet-notes/{notes[0]['id']}", headers=H).status_code == 200
    assert (
        client.post("/api/v1/projets/nlh/notes", headers=H, json={"texte": "   "}).status_code
        == 422
    )
    assert (
        client.post("/api/v1/projets/inconnu/notes", headers=H, json={"texte": "x"}).status_code
        == 422
    )


def test_autre_projet_phases_taches(client):
    obj = client.post(
        "/api/v1/objectifs", headers=H, json={"titre": "Lancer l'appli", "domaine": "projet-perso"}
    ).json()
    r = client.post(
        "/api/v1/projets",
        headers=H,
        json={"titre": "Appli Jarvis mobile", "objectif_id": obj["id"]},
    )
    p = r.json()["projets"][0]
    assert (
        p["titre"] == "Appli Jarvis mobile" and p["objectif_id"] == obj["id"] and p["liens"] == []
    )
    r = client.post(f"/api/v1/projets/{p['id']}/phases", headers=H, json={"titre": "Maquettes"})
    ph = r.json()["projets"][0]["phases"][0]
    r = client.post(
        f"/api/v1/projet-phases/{ph['id']}/taches", headers=H, json={"titre": "Écran d'accueil"}
    )
    t = r.json()["projets"][0]["phases"][0]["taches"][0]
    r = client.patch(f"/api/v1/projet-taches/{t['id']}", headers=H, json={"fait": True})
    p = r.json()["projets"][0]
    assert (p["faites"], p["total"]) == (1, 1)
    client.post(
        f"/api/v1/projets/{p['id']}/liens",
        headers=H,
        json={"titre": "Figma", "url": "https://figma.com"},
    )
    assert (
        client.get("/api/v1/projets", headers=H).json()["projets"][0]["liens"][0]["titre"]
        == "Figma"
    )
    assert (
        client.patch(f"/api/v1/projets/{p['id']}", headers=H, json={"statut": "bof"}).status_code
        == 422
    )
    r = client.patch(f"/api/v1/projets/{p['id']}", headers=H, json={"statut": "termine"})
    assert r.json()["projets"] == []


def test_projet_erreurs(client):
    assert (
        client.post(
            "/api/v1/projets", headers=H, json={"titre": "X", "objectif_id": 999}
        ).status_code
        == 422
    )
    assert (
        client.post("/api/v1/projets/999/phases", headers=H, json={"titre": "X"}).status_code == 422
    )
    assert (
        client.post("/api/v1/projet-phases/999/taches", headers=H, json={"titre": "X"}).status_code
        == 422
    )
    assert (
        client.patch("/api/v1/projet-taches/999", headers=H, json={"fait": True}).status_code == 404
    )
    assert (
        client.patch("/api/v1/projet-liens/999", headers=H, json={"titre": "X"}).status_code == 404
    )
