"""Objectifs mesurés automatiquement, cartes de l'accueil, ajout de concentration, to-do NLH."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api import jarvis as api_jarvis
from src.api.main import app
from src.services import journal as journal_svc
from src.services import mesures

H = {"Authorization": "Bearer secret"}
JOUR = dt.date(2026, 12, 10)


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(api_jarvis, "today_local", lambda: JOUR)
    monkeypatch.setattr(api_jarvis, "now_local", lambda: dt.datetime(2026, 12, 10, 18, 0))
    return TestClient(app)


def _jour(n):
    return (JOUR - dt.timedelta(days=n)).isoformat()


def test_objectif_sommeil_mesure_depuis_le_journal(client):
    # Lever le matin, coucher le soir : la nuit du jour J commence au coucher de J-1.
    jours = {
        0: {"lever": "07:00"},
        1: {"coucher": "23:00", "lever": "07:00"},
        2: {"coucher": "00:00", "lever": "07:30"},
        3: {"coucher": "23:30"},
    }
    for n, saisie in jours.items():
        journal_svc.enregistrer(_jour(n), saisie)
    r = client.post(
        "/api/v1/objectifs",
        headers=H,
        json={"titre": "Sommeil", "domaine": "sport", "mesure": "sommeil_nuit", "cible": 480},
    )
    o = r.json()
    m = o["mesure"]
    assert m["valeur"] == round((480 + 420 + 480) / 3, 1)  # moyenne des nuits renseignées
    assert o["avancement"] == round(m["valeur"] / 480, 3) and o["etat"] == "ok"
    assert len(m["serie"]) == 14 and m["serie"][-1]["date"] == "2026-12-10"


def test_objectif_ecran_au_plus_et_seances(client):
    journal_svc.enregistrer(_jour(0), {"ecran_min": 300})
    journal_svc.enregistrer(_jour(1), {"ecran_min": 200})
    r = client.post(
        "/api/v1/objectifs",
        headers=H,
        json={"titre": "Écran", "domaine": "autre", "mesure": "ecran_jour", "cible": 240},
    )
    assert r.json()["mesure"]["valeur"] == 250 and r.json()["avancement"] == round(240 / 250, 3)
    journal_svc.enregistrer(
        _jour(2),
        {},
        [{"categorie": "Piscine", "duree_min": 45}, {"categorie": "Kiné", "duree_min": 30}],
    )
    r = client.post(
        "/api/v1/objectifs",
        headers=H,
        json={"titre": "Sport", "domaine": "sport", "mesure": "seances_semaine"},
    )
    o = r.json()
    assert o["mesure"]["cible"] == 3 and o["mesure"]["valeur"] == 1  # kiné non compté
    assert o["etat"] == "retard"


def test_mesure_invalide_et_patch(client):
    r = client.post(
        "/api/v1/objectifs", headers=H, json={"titre": "X", "domaine": "sport", "mesure": "magie"}
    )
    assert r.status_code == 422 and "Mesure inconnue" in r.json()["detail"]
    oid = client.post(
        "/api/v1/objectifs", headers=H, json={"titre": "Quota", "domaine": "ecole"}
    ).json()["id"]
    r = client.patch(
        f"/api/v1/objectifs/{oid}", headers=H, json={"mesure": "concentration_jour", "cible": 360}
    )
    assert r.json()["mesure"]["code"] == "concentration_jour" and r.json()["mesure"]["cible"] == 360


def test_avancement_sens_max():
    assert mesures.avancement("ecran_jour", 200, 240) == 1.0
    assert mesures.avancement("ecran_jour", 480, 240) == 0.5
    assert mesures.avancement("sommeil_nuit", None, 450) == 0.0


def test_ajout_manuel_de_concentration_et_tendance(client):
    for n in range(1, 8):
        journal_svc.enregistrer(_jour(n), {"focus_min": 60})
    journal_svc.enregistrer(_jour(0), {"focus_min": 30, "notions": "Graphes"})
    r = client.post(
        "/api/v1/concentration/ajouter", headers=H, json={"minutes": 45, "domaine": "ecole"}
    )
    assert r.status_code == 201
    assert journal_svc.lire(_jour(0))["focus_min"] == 75  # 30 + 45, notions gardées
    assert journal_svc.lire(_jour(0))["notions"] == "Graphes"
    c = r.json()["accueil"]["concentration"]
    assert c["aujourdhui_min"] == 75 and c["moyenne_7j_min"] == 60 and c["ecart_min"] == 15
    assert c["serie_14j"] == [0] * 6 + [60] * 7 + [75]  # aperçu de la carte, du plus ancien
    assert r.json()["sessions"][-1]["duree_min"] == 45
    assert (
        client.post("/api/v1/concentration/ajouter", headers=H, json={"minutes": 0}).status_code
        == 422
    )


def test_ajout_de_concentration_un_jour_passe(client):
    journal_svc.enregistrer(_jour(3), {"focus_min": 20})
    r = client.post(
        "/api/v1/concentration/ajouter",
        headers=H,
        json={"minutes": 90, "domaine": "ecole", "date": _jour(3)},
    )
    assert r.status_code == 201
    assert r.json()["date"] == _jour(3)  # l'état renvoyé est celui du jour choisi
    s = r.json()["sessions"][-1]
    assert s["heure_debut"] == "22:29" and s["heure_fin"] == "23:59" and s["duree_min"] == 90
    assert journal_svc.lire(_jour(3))["focus_min"] == 110
    assert journal_svc.lire(_jour(0)) is None  # aujourd'hui n'est pas touché


@pytest.mark.parametrize("date", ["2026-12-11", "10/12/2026"])
def test_ajout_de_concentration_date_refusee(client, date):
    r = client.post("/api/v1/concentration/ajouter", headers=H, json={"minutes": 30, "date": date})
    assert r.status_code == 422


def test_courbe_de_concentration(client):
    journal_svc.enregistrer(_jour(0), {"focus_min": 120})
    journal_svc.enregistrer(_jour(2), {"focus_min": 60})
    journal_svc.enregistrer(_jour(40), {"focus_min": 999})  # hors fenêtre
    c = client.get("/api/v1/concentration/courbe?jours=30", headers=H).json()
    assert len(c["points"]) == 30
    assert c["points"][-1] == {"date": _jour(0), "minutes": 120}
    assert c["points"][-3] == {"date": _jour(2), "minutes": 60}
    assert c["total_min"] == 180 and c["moyenne_min"] == 6 and c["jours_actifs"] == 2
    assert client.get("/api/v1/concentration/courbe?jours=3", headers=H).status_code == 422


def test_tendances_sport_en_phrases(client):
    journal_svc.enregistrer(_jour(1), {}, [{"categorie": "Piscine", "duree_min": 60}])
    journal_svc.enregistrer(_jour(2), {}, [{"categorie": "Piscine", "duree_min": 60}])
    journal_svc.enregistrer(_jour(9), {}, [{"categorie": "Piscine", "duree_min": 30}])
    phrases = client.get("/api/v1/accueil", headers=H).json()["sport"]["phrases"]
    assert phrases[0] == "2 h 00 de sport cette semaine (+1 h 30 par rapport à la semaine dernière)"
    assert "+100 % de séances « Piscine » cette semaine" in phrases
    assert "2 h 30 de « Piscine » sur 30 jours" in phrases


def test_devoirs_tries_du_plus_proche_au_plus_lointain(client):
    for titre, date in [
        ("Final", "2027-01-07"),
        ("TD05", "2026-12-12"),
        ("Soutenance", "2026-12-11"),
    ]:
        client.post(
            "/api/v1/ecole/travaux",
            headers=H,
            json={"genre": "devoir", "titre": titre, "date_echeance": date},
        )
    devoirs = client.get("/api/v1/accueil", headers=H).json()["devoirs"]
    assert [d["titre"] for d in devoirs] == ["Soutenance", "TD05", "Final"]
    assert devoirs[0]["jours_restants"] == 1


def test_todo_nlh_importee_et_cochable(client):
    t = client.get("/api/v1/accueil", headers=H).json()["nlh_todo"]
    assert (t["faites"], t["total"]) == (3, 12)
    premiere = t["prochaines"][0]
    assert premiere["libelle"].startswith("Choisir le statut légal")
    r = client.patch(f"/api/v1/projet-todo/{premiere['id']}", headers=H, json={"fait": True})
    assert sum(1 for x in r.json()["nlh"]["todo"] if x["fait"]) == 4
    assert (
        client.patch("/api/v1/projet-todo/9999", headers=H, json={"fait": True}).status_code == 404
    )


def test_seance_avec_heure_de_debut_renvoyee_deux_fois(client):
    """Minuteur Scriptable ou page hors ligne : la vraie heure compte, un renvoi est ignoré."""
    seance = {"minutes": 25, "domaine": "ecole", "debut": "2026-12-10T15:01:37"}
    r = client.post("/api/v1/concentration/ajouter", headers=H, json=seance)
    assert r.status_code == 201 and r.json()["deja"] is False
    s = r.json()["sessions"][-1]
    assert (s["heure_debut"], s["heure_fin"], s["duree_min"]) == ("15:01", "15:26", 25)
    r = client.post("/api/v1/concentration/ajouter", headers=H, json=seance)
    assert r.status_code == 201 and r.json()["deja"] is True
    assert journal_svc.lire(_jour(0))["focus_min"] == 25  # compté une seule fois
    assert len(r.json()["sessions"]) == 1


def test_seance_d_un_autre_jour_et_seance_future(client):
    r = client.post(
        "/api/v1/concentration/ajouter",
        headers=H,
        json={"minutes": 50, "debut": "2026-12-08T23:30:00"},  # coupée à minuit
    )
    assert r.status_code == 201 and r.json()["date"] == "2026-12-08"
    assert r.json()["sessions"][-1]["heure_fin"] == "23:59"
    assert journal_svc.lire("2026-12-08")["focus_min"] == 50
    futur = {"minutes": 25, "debut": "2026-12-10T17:50:00"}  # finirait à 18 h 15, il est 18 h
    assert client.post("/api/v1/concentration/ajouter", headers=H, json=futur).status_code == 422
