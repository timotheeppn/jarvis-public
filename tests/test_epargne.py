"""Épargne de la page Finances : livrets saisis à la main, projets et somme à mettre de côté."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.services import budget, epargne
from src.services.budget import BudgetInvalide

H = {"Authorization": "Bearer secret"}
NOEL = dt.date(2026, 12, 22)


def test_mois_restants_et_effort_mensuel():
    # Permis visé en juin 2027, on est en décembre : décembre à mai, 6 versements.
    assert epargne.mois_restants(NOEL, dt.date(2027, 6, 15)) == 6
    assert epargne.par_mois(120000, NOEL, dt.date(2027, 6, 15)) == 20000
    assert epargne.par_mois(100001, NOEL, dt.date(2027, 6, 1)) == 16667  # arrondi au-dessus
    # Ce mois-ci ou déjà passé : tout de suite ; sans date : pas de rythme ; atteint : 0.
    assert epargne.par_mois(5000, NOEL, dt.date(2026, 12, 31)) == 5000
    assert epargne.par_mois(5000, NOEL, dt.date(2025, 1, 1)) == 5000
    assert epargne.par_mois(5000, NOEL, None) is None
    assert epargne.par_mois(-10, NOEL, dt.date(2027, 6, 1)) == 0


def _p(nom, cible, mis=0, date=None):
    return {"nom": nom, "cible_centimes": cible, "mis_de_cote_centimes": mis, "date_cible": date}


def test_projection_projets_finances_l_un_apres_l_autre():
    """400 €/mois de côté : permis (1 200 €, 200 € déjà) puis Martinique (2 000 €)."""
    projets = [_p("Permis", 120000, 20000, "2027-02-01"), _p("Martinique", 200000, 0, "2027-08-01")]
    epargne.projeter(projets, 40000, NOEL)
    permis, voyage = projets
    # 1 000 € restants / 400 → 3 mois : décembre, janvier, février
    assert (permis["mois_pour_atteindre"], permis["atteint_le"]) == (3, "2027-02")
    assert permis["en_retard"] is False
    # puis 2 000 € : 3 000 € cumulés / 400 → 8 mois, juillet 2027, avant août
    assert (voyage["mois_pour_atteindre"], voyage["atteint_le"]) == (8, "2027-07")
    assert voyage["en_retard"] is False
    tard = [_p("Permis", 120000, 0, "2027-01-01")]
    epargne.projeter(tard, 40000, NOEL)
    assert tard[0]["atteint_le"] == "2027-02" and tard[0]["en_retard"] is True
    sans_marge = [_p("Permis", 120000), _p("Fini", 1000, 1000)]
    epargne.projeter(sans_marge, 0, NOEL)  # frais fixes ≥ revenus
    assert sans_marge[0]["atteint_le"] is None and sans_marge[1]["atteint_le"] == "2026-12"


def test_projet_et_livret(db):
    pid = epargne.creer_projet("Permis moto", 120000, "2027-06-15", NOEL)
    epargne.creer_projet("Voyage en Martinique", 200000, None, NOEL)
    assert epargne.mettre_de_cote(pid, 30000, "  premier versement ", NOEL)
    assert epargne.mettre_de_cote(pid, -5000, None, NOEL)  # on reprend un peu
    assert not epargne.mettre_de_cote(999, 100, None, NOEL)
    with pytest.raises(BudgetInvalide):
        epargne.mettre_de_cote(pid, 0, None, NOEL)
    with pytest.raises(BudgetInvalide):
        epargne.creer_projet("Sans date valide", 100, "juin", NOEL)
    epargne.regler_livret("Livret A", 250000, NOEL)
    epargne.regler_livret("Livret A", 260000, NOEL)  # même nom : mise à jour
    e = epargne.etat(NOEL)
    permis, voyage = e["projets"]  # avec date d'abord
    assert (permis["mis_de_cote_centimes"], permis["reste_centimes"]) == (25000, 95000)
    assert (permis["par_mois_centimes"], permis["mois_restants"]) == (15834, 6)
    assert permis["mouvements"][0]["note"] is None and permis["mouvements"][1]["note"] == (
        "premier versement"
    )
    assert voyage["par_mois_centimes"] is None
    assert (e["total_livrets_centimes"], e["effort_mensuel_centimes"]) == (260000, 15834)
    t = budget.tableau("2026-12", NOEL)  # salaire 1 500 €, frais fixes : courses 300 €
    budget.modifier_ligne(t["revenus_lignes"][0]["id"], None, 150000)
    courses = next(c for c in t["categories"] if c["nom"] == "Courses")
    budget.modifier_categorie(courses["id"], 30000, None)
    e = epargne.etat(NOEL)
    assert (e["capacite_mensuelle_centimes"], e["source_revenus"]) == (120000, "détaillés")
    assert e["projets"][0]["atteint_le"] == "2026-12"  # 950 € restants < 1 200 € ce mois-ci
    assert epargne.modifier_projet(pid, {"archive": True})
    assert [p["nom"] for p in epargne.etat(NOEL)["projets"]] == ["Voyage en Martinique"]


def test_api_epargne(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "today_local", lambda: NOEL)
    client = TestClient(app)
    e = client.post(
        "/api/v1/finances/epargne/projets",
        json={"nom": "Permis moto", "cible_centimes": 120000, "date_cible": "2027-06-15"},
        headers=H,
    ).json()
    pid = e["projets"][0]["id"]
    e = client.post(
        f"/api/v1/finances/epargne/projets/{pid}/mouvements",
        json={"montant_centimes": 20000},
        headers=H,
    ).json()
    assert e["projets"][0]["par_mois_centimes"] == 16667
    assert (
        client.post(
            f"/api/v1/finances/epargne/projets/{pid}/mouvements",
            json={"montant_centimes": 12.5},
            headers=H,
        ).status_code
        == 422
    )  # jamais de float pour de l'argent
    e = client.patch(
        f"/api/v1/finances/epargne/projets/{pid}", json={"date_cible": None}, headers=H
    ).json()
    assert e["projets"][0]["par_mois_centimes"] is None
    e = client.put(
        "/api/v1/finances/epargne/livrets",
        json={"nom": "LDD", "solde_centimes": 50000},
        headers=H,
    ).json()
    lid = e["livrets"][0]["id"]
    assert (
        client.delete(f"/api/v1/finances/epargne/livrets/{lid}", headers=H).json()["livrets"] == []
    )
    assert (
        client.delete(f"/api/v1/finances/epargne/projets/{pid}", headers=H).json()["projets"] == []
    )
    assert client.delete("/api/v1/finances/epargne/projets/999", headers=H).status_code == 404
