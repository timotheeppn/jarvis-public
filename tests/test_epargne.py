"""Épargne de la page Finances : livrets saisis à la main, projets et somme à mettre de côté."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.services import budget, epargne, plan_epargne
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


def _plan(projets, capacite, livrets=(), seuil=100000, reste=None, revenus=200000, frais=50000):
    livrets = [{"id": i, "nom": n, "solde_centimes": c} for i, (n, c) in enumerate(livrets)]
    return plan_epargne.plan(
        projets,
        livrets,
        seuil,
        capacite,
        capacite if reste is None else reste,
        revenus,
        frais,
        NOEL,
    )


def test_projets_finances_l_un_apres_l_autre():
    """400 €/mois de côté, sans livret saisi : permis (1 200 €, 200 € déjà) puis Martinique."""
    projets = [_p("Permis", 120000, 20000, "2027-02-01"), _p("Martinique", 200000, 0, "2027-08-01")]
    plan = _plan(projets, 40000)
    permis, voyage = projets
    # 1 000 € restants / 400 → 3 mois : décembre, janvier, février
    assert (permis["mois_pour_atteindre"], permis["atteint_le"]) == (3, "2027-02")
    # puis 2 000 € : 3 000 € cumulés / 400 → 8 mois, juillet 2027, avant août
    assert (voyage["mois_pour_atteindre"], voyage["atteint_le"]) == (8, "2027-07")
    assert not permis["en_retard"] and not voyage["en_retard"] and plan["faisable"]
    assert plan["tout_atteint_le"] == "2027-07"
    assert plan["ce_mois_ci"] == [{"nom": "Permis", "centimes": 40000}]
    assert plan["messages"][0]["niveau"] == "info"  # ajoute tes livrets
    assert any("Tout est finançable" in m["texte"] for m in plan["messages"])
    sans_marge = [_p("Permis", 120000), _p("Fini", 1000, 1000)]
    plan = _plan(sans_marge, 0, revenus=100000, frais=120000)  # frais fixes ≥ revenus
    assert sans_marge[0]["atteint_le"] is None and sans_marge[1]["atteint_le"] == "2026-12"
    assert plan["messages"][0]["niveau"] == "alerte" and not plan["faisable"]


def test_projet_sans_date_recoit_une_date_estimee():
    projets = [_p("Moto", 300000)]
    _plan(projets, 50000)
    assert (projets[0]["atteint_le"], projets[0]["en_retard"]) == ("2027-05", False)
    assert projets[0]["placement"].startswith("Livret A")  # 6 mois : court terme


def test_livrets_au_dessus_du_seuil_financent_d_abord():
    """3 500 € sur les livrets, seuil 1 000 €, 300 € déjà réservés au permis : 2 200 € libres."""
    projets = [_p("Permis", 120000, 30000, "2027-06-01"), _p("Voyage", 200000)]
    plan = _plan(projets, 40000, livrets=[("Livret A", 250000), ("LDDS", 100000)])
    permis, voyage = projets
    assert (permis["pris_sur_livrets_centimes"], permis["reste_centimes"]) == (90000, 0)
    assert permis["atteint_le"] == "2026-12"
    # 1 300 € pris sur les livrets, 700 € à épargner : 2 mois
    assert (voyage["pris_sur_livrets_centimes"], voyage["reste_centimes"]) == (130000, 70000)
    assert voyage["atteint_le"] == "2027-01" and plan["libre_centimes"] == 0
    assert plan["ce_mois_ci"] == [{"nom": "Voyage", "centimes": 40000}]
    assert any("financent déjà" in m["texte"] for m in plan["messages"])


def test_livrets_sous_le_seuil_remis_a_niveau_avant_les_projets():
    projets = [_p("Permis", 40000)]
    plan = _plan(projets, 20000, livrets=[("Livret A", 60000)])
    # 400 € manquent au matelas (2 mois), puis 400 € de permis : 4 mois
    assert (plan["manque_matelas_centimes"], plan["mois_matelas"]) == (40000, 2)
    assert projets[0]["atteint_le"] == "2027-03"
    assert plan["ce_mois_ci"] == [{"nom": "Matelas (livrets)", "centimes": 20000}]
    assert plan["messages"][0]["niveau"] == "attention"
    plan = _plan([_p("Permis", 40000)], 20000, livrets=[("Livret A", 60000)], seuil=0)
    assert plan["manque_matelas_centimes"] == 0 and plan["libre_centimes"] == 20000


def test_projet_en_retard_dit_ce_qu_il_manque():
    """1 200 € pour fin janvier : 2 versements possibles (décembre, janvier) → 600 €/mois."""
    projets = [_p("Permis", 120000, 0, "2027-01-31")]
    plan = _plan(projets, 40000, reste=90000)
    p = projets[0]
    assert (p["atteint_le"], p["en_retard"], p["manque_par_mois_centimes"]) == (
        "2027-02",
        True,
        20000,
    )
    assert not plan["faisable"]
    texte = next(m["texte"] for m in plan["messages"] if m["niveau"] == "attention")
    assert "200 € de plus par mois" in texte and "relève ton épargne possible" in texte
    plan = _plan([_p("Permis", 120000, 0, "2027-01-31")], 40000)  # rien de plus après les frais
    assert "repousse la date" in next(
        m["texte"] for m in plan["messages"] if m["niveau"] == "attention"
    )


def test_regles_de_placement_et_de_plafond():
    assert plan_epargne.placement(12).startswith("Livret A")
    assert "fonds en euros" in plan_epargne.placement(36)
    assert "actions" in plan_epargne.placement(72)
    assert [plan_epargne.type_livret(n) for n in ("Livret A", "LDD", "lep Boursorama", "PEL")] == [
        "Livret A",
        "LDDS",
        "LEP",
        None,
    ]
    plan = _plan([], 0, livrets=[("Livret A", 2295000)], seuil=100000, frais=50000)
    textes = [m["texte"] for m in plan["messages"]]
    assert any("au plafond" in t for t in textes) and any("LEP" in t for t in textes)
    assert plan_epargne.eur(123456) == "1\u202f234,56 €" and plan_epargne.eur(-5000) == "-50 €"
    # seuil de 1 000 € pour 500 € de frais fixes : 2 mois, moins que les 3 conseillés
    assert any("2,0 mois de frais fixes" in t for t in textes)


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
    assert permis["mis_de_cote_centimes"] == 25000
    # 2 600 € de livrets − 1 000 € de seuil − 250 € réservés : 1 350 € libres, 950 pour le permis
    assert (permis["pris_sur_livrets_centimes"], permis["reste_centimes"]) == (95000, 0)
    assert permis["par_mois_centimes"] == 0 and permis["mois_restants"] == 6
    assert voyage["pris_sur_livrets_centimes"] == 40000
    assert permis["mouvements"][0]["note"] is None and permis["mouvements"][1]["note"] == (
        "premier versement"
    )
    assert voyage["par_mois_centimes"] is None
    assert (e["total_livrets_centimes"], e["plan"]["seuil_centimes"]) == (260000, 100000)
    epargne.regler_seuil(225000)  # seuil relevé : les livrets ne financent plus que 100 €
    permis = epargne.etat(NOEL)["projets"][0]
    assert (permis["pris_sur_livrets_centimes"], permis["par_mois_centimes"]) == (10000, 14167)
    with pytest.raises(BudgetInvalide):
        epargne.regler_seuil(-1)
    t = budget.tableau("2026-12", NOEL)  # salaire 1 500 €, frais fixes : courses 300 €
    budget.modifier_ligne(t["revenus_lignes"][0]["id"], None, 150000)
    courses = next(c for c in t["categories"] if c["nom"] == "Courses")
    budget.modifier_categorie(courses["id"], 30000, None)
    e = epargne.etat(NOEL)
    assert (e["capacite_mensuelle_centimes"], e["source_revenus"]) == (120000, "détaillés")
    assert e["projets"][0]["atteint_le"] == "2026-12"  # 850 € restants < 1 200 € ce mois-ci
    assert epargne.modifier_projet(pid, {"archive": True})
    assert [p["nom"] for p in epargne.etat(NOEL)["projets"]] == ["Voyage en Martinique"]


def test_descriptif_d_un_projet(db):
    pid = epargne.creer_projet("Ordinateur", 30000, None, NOEL, "  16 Go, bon écran  ")
    assert epargne.etat(NOEL)["projets"][0]["description"] == "16 Go, bon écran"
    epargne.modifier_projet(pid, {"cible_centimes": 35000})  # le descriptif reste
    assert epargne.etat(NOEL)["projets"][0]["description"] == "16 Go, bon écran"
    epargne.modifier_projet(pid, {"description": None})
    assert epargne.etat(NOEL)["projets"][0]["description"] is None
    with pytest.raises(BudgetInvalide):
        epargne.creer_projet("Trop long", 100, None, NOEL, "x" * 501)


def test_api_epargne(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "today_local", lambda: NOEL)
    client = TestClient(app)
    e = client.post(
        "/api/v1/finances/epargne/projets",
        json={
            "nom": "Permis moto",
            "cible_centimes": 120000,
            "date_cible": "2027-06-15",
            "description": "20 h de conduite",
        },
        headers=H,
    ).json()
    assert e["projets"][0]["description"] == "20 h de conduite"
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


def test_epargne_possible_plafonne_la_capacite(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "today_local", lambda: NOEL)
    client = TestClient(app)
    salaire = budget.tableau("2026-12", NOEL)["revenus_lignes"][0]["id"]
    budget.modifier_ligne(salaire, None, 200000)
    e = client.get("/api/v1/finances/epargne", headers=H).json()
    assert e["epargne_max_centimes"] is None and e["capacite_mensuelle_centimes"] == 200000
    e = client.put(
        "/api/v1/finances/epargne/max", json={"max_mensuel_centimes": 50000}, headers=H
    ).json()
    assert e["reste_apres_frais_centimes"] == 200000
    assert (e["epargne_max_centimes"], e["capacite_mensuelle_centimes"]) == (50000, 50000)
    # plafond au-dessus de ce qui reste : c'est ce qui reste qui compte
    e = client.put(
        "/api/v1/finances/epargne/max", json={"max_mensuel_centimes": 900000}, headers=H
    ).json()
    assert e["capacite_mensuelle_centimes"] == 200000
    e = client.put("/api/v1/finances/epargne/max", json={"max_mensuel_centimes": None}, headers=H)
    assert e.json()["epargne_max_centimes"] is None
    for faux in (-1, 12.5):
        assert (
            client.put(
                "/api/v1/finances/epargne/max", json={"max_mensuel_centimes": faux}, headers=H
            ).status_code
            == 422
        )
