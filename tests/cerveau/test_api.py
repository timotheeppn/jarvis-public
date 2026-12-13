"""API /api/v1/cerveau : jeton, ajout, lecture, validation, refus, annulation."""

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
    monkeypatch.setattr(api_jarvis, "today_local", lambda: dt.date(2026, 12, 4))
    return TestClient(app)


def test_jeton_obligatoire(client):
    assert client.get("/api/v1/cerveau/notes/2026-12-04").status_code == 401
    assert client.post("/api/v1/cerveau/notes", json={"texte": "x"}).status_code == 401


def test_parcours_complet(client):
    r = client.post(
        "/api/v1/cerveau/notes",
        headers=H,
        json={"texte": "- [ ] TD 3 @etudes demain\nIdée: un quiz", "source": "telephone"},
    )
    assert r.status_code == 201
    etat = r.json()
    assert etat["date"] == "2026-12-04" and etat["morceaux"][0]["source"] == "telephone"
    td, quiz = etat["propositions"]
    assert (td["type"], td["axe"], td["echeance"]) == ("tache", "etudes", "2026-12-05")
    assert quiz["type"] == "idee"

    r = client.post(f"/api/v1/cerveau/propositions/{td['id']}/valider", headers=H)
    assert r.status_code == 200
    valide = next(p for p in r.json()["propositions"] if p["id"] == td["id"])
    assert valide["statut"] == "validee" and valide["destination_table"] == "taches"
    action_id = r.json()["action_id"]
    assert client.get("/api/v1/ecole", headers=H).json()["devoirs"][0]["titre"] == "TD 3"

    r = client.post(f"/api/v1/cerveau/propositions/{td['id']}/valider", headers=H)
    assert r.status_code == 409

    r = client.post(f"/api/v1/cerveau/actions/{action_id}/annuler", headers=H)
    assert r.status_code == 200
    assert client.get("/api/v1/ecole", headers=H).json()["devoirs"] == []

    r = client.post(f"/api/v1/cerveau/propositions/{quiz['id']}/refuser", headers=H)
    assert r.status_code == 200
    refusees = client.get("/api/v1/cerveau/propositions?statut=refusee", headers=H).json()
    assert [p["titre"] for p in refusees] == ["un quiz"]
    assert len(client.get("/api/v1/cerveau/propositions?statut=proposee", headers=H).json()) == 1

    lu = client.get("/api/v1/cerveau/notes/aujourdhui", headers=H).json()
    assert lu["texte"] == "- [ ] TD 3 @etudes demain\nIdée: un quiz"


def test_valider_avec_corrections(client):
    etat = client.post("/api/v1/cerveau/notes", headers=H, json={"texte": "appeler Paul"}).json()
    pid = etat["propositions"][0]["id"]
    assert client.post(f"/api/v1/cerveau/propositions/{pid}/valider", headers=H).status_code == 409
    r = client.post(
        f"/api/v1/cerveau/propositions/{pid}/valider",
        headers=H,
        json={"type": "tache", "echeance": "2026-12-10"},
    )
    assert r.status_code == 200 and r.json()["propositions"][0]["echeance"] == "2026-12-10"


@pytest.mark.parametrize(
    ("methode", "chemin", "corps", "statut"),
    [
        ("post", "/api/v1/cerveau/notes", {"texte": " "}, 422),
        ("post", "/api/v1/cerveau/notes", {"texte": "x", "source": "montre"}, 422),
        ("post", "/api/v1/cerveau/notes", {"texte": "x", "date": "demain"}, 422),
        ("get", "/api/v1/cerveau/notes/04-12-2026", None, 422),
        ("get", "/api/v1/cerveau/propositions?statut=rien", None, 422),
        ("post", "/api/v1/cerveau/propositions/999/valider", None, 404),
        ("post", "/api/v1/cerveau/propositions/999/refuser", None, 404),
        ("post", "/api/v1/cerveau/actions/999/annuler", None, 404),
    ],
)
def test_erreurs(client, methode, chemin, corps, statut):
    r = getattr(client, methode)(chemin, headers=H, **({"json": corps} if corps else {}))
    assert r.status_code == statut
    assert isinstance(r.json()["detail"], (str, list))


def test_note_d_un_autre_jour(client):
    r = client.post(
        "/api/v1/cerveau/notes", headers=H, json={"texte": "TODO: x demain", "date": "2026-11-30"}
    )
    assert r.json()["date"] == "2026-11-30"
    assert r.json()["propositions"][0]["echeance"] == "2026-12-01"  # relatif au jour de la note
    assert client.get("/api/v1/cerveau/notes/2026-12-04", headers=H).json()["propositions"] == []


def test_reperer_date_pendant_la_saisie(client):
    # 4 décembre 2026 : un vendredi.
    r = client.get(
        "/api/v1/cerveau/date", headers=H, params={"texte": "appeler le garage pour demain soir"}
    )
    assert r.json() == {"date": "2026-12-05", "debut": 18, "fin": 29}
    r = client.get(
        "/api/v1/cerveau/date", headers=H, params={"texte": "TD dans 2 jours", "ref": "2026-12-10"}
    )
    assert r.json()["date"] == "2026-12-12"
    assert (
        client.get("/api/v1/cerveau/date", headers=H, params={"texte": "rien ici"}).json()["date"]
        is None
    )


def test_note_ecrite_hors_ligne_garde_son_heure(client):
    """Note écrite la nuit, PC éteint, envoyée le matin : « demain » reste le jour qui commence."""
    r = client.post(
        "/api/v1/cerveau/notes",
        headers=H,
        json={
            "texte": "- [ ] appeler le garage demain",
            "date": "2026-12-04",
            "ecrit_le": "2026-12-04T00:30",
            "source": "telephone",
        },
    )
    assert r.status_code == 201
    etat = r.json()
    assert etat["morceaux"][0]["ajoute_le"].startswith("2026-12-04 00:30")
    (p,) = etat["propositions"]
    assert p["echeance"] == "2026-12-04"  # R-NUIT : à 0 h 30, « demain » = ce jour-là
