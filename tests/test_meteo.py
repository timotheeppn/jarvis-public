"""Météo : réglage des villes, lecture d'Open-Meteo, pannes. Jamais d'appel réseau."""

from __future__ import annotations

import datetime as dt

import pytest
import requests
from fastapi.testclient import TestClient

from src.api import main
from src.cerveau import question
from src.services import meteo

JOUR = dt.date(2028, 2, 28)
LIEU = {
    "daily": {
        "time": ["2028-02-28", "2028-02-29", "2028-03-01"],
        "weather_code": [61, 0, None],
        "temperature_2m_min": [-0.4, 3.6, None],
        "temperature_2m_max": [7.5, 12.2, None],
        "precipitation_probability_max": [80, None, None],
    }
}


class Reponse:
    def __init__(self, corps):
        self.corps = corps

    def raise_for_status(self):
        pass

    def json(self):
        return self.corps


@pytest.fixture
def reseau(monkeypatch):
    """Faux Open-Meteo : `appels` compte les demandes, `panne` le coupe, `heure` avance l'horloge."""
    etat = {"appels": [], "panne": False, "heure": 0.0, "corps": [LIEU, LIEU]}

    def get(url, params, timeout):
        etat["appels"].append(params)
        if etat["panne"]:
            raise requests.ConnectionError
        return Reponse(etat["corps"])

    monkeypatch.setattr(meteo.requests, "get", get)
    monkeypatch.setattr(meteo.time, "monotonic", lambda: etat["heure"])
    monkeypatch.setattr(meteo, "_cache", {})
    monkeypatch.setenv("METEO_VILLES", "Paris 48.857 2.352; La Rochelle 46.16 -1.15")
    return etat


def test_villes_mal_ecrites_ignorees(monkeypatch):
    monkeypatch.setenv("METEO_VILLES", "Paris 48.857 2.352; Lyon; ; Nulle part 95 2; X nan 1")
    assert meteo.villes() == [("Paris", 48.857, 2.352)]


def test_sans_reglage_rien_ne_sort(reseau, monkeypatch):
    monkeypatch.setenv("METEO_VILLES", "")
    assert meteo.previsions(JOUR) == []
    assert reseau["appels"] == []


def test_previsions_et_memoire(reseau):
    villes = meteo.previsions(JOUR)
    assert [v["ville"] for v in villes] == ["Paris", "La Rochelle"]
    assert villes[0]["jours"] == [
        {"date": "2028-02-28", "ciel": "pluie", "min": 0, "max": 8, "pluie_pct": 80},
        {"date": "2028-02-29", "ciel": "soleil", "min": 4, "max": 12, "pluie_pct": None},
    ]  # le jour sans valeur est sauté
    assert reseau["appels"][0]["latitude"] == "48.857,46.16"
    # Après minuit, la veille n'est plus « aujourd'hui », même sans nouvel appel.
    assert meteo.previsions(dt.date(2028, 2, 29))[0]["jours"][0]["date"] == "2028-02-29"
    assert len(reseau["appels"]) == 1


def test_panne_garde_les_dernieres_puis_les_oublie(reseau):
    assert meteo.previsions(JOUR)
    reseau["panne"] = True
    reseau["heure"] = 3600
    assert meteo.previsions(JOUR)
    assert meteo.previsions(JOUR)
    assert len(reseau["appels"]) == 2  # pas de nouvel essai avant 5 min
    reseau["heure"] = 7 * 3600
    assert meteo.previsions(JOUR) == []


@pytest.mark.parametrize("corps", [[], [{}, {}], {"error": True, "reason": "…"}, "non"])
def test_reponse_inattendue(reseau, corps):
    reseau["corps"] = corps
    assert meteo.previsions(JOUR) == []


def test_une_seule_ville(reseau, monkeypatch):
    monkeypatch.setenv("METEO_VILLES", "Paris 48.857 2.352")
    reseau["corps"] = LIEU
    assert [v["ville"] for v in meteo.previsions(JOUR)] == ["Paris"]


def test_codes_du_ciel():
    codes = {0: "soleil", 2: "éclaircies", 3: "couvert", 45: "brouillard", 51: "bruine",
             56: "pluie verglaçante", 65: "pluie", 66: "pluie verglaçante", 75: "neige",
             80: "averses", 85: "neige", 95: "orage", 99: "orage"}  # fmt: skip
    assert {c: meteo.ciel(c) for c in codes} == codes


def test_route_et_discussion(reseau, db, conn, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "jeton-test")
    monkeypatch.setattr("src.api.routes.commun.today_local", lambda: JOUR)
    r = TestClient(main.app).get("/api/v1/meteo", headers={"Authorization": "Bearer jeton-test"})
    assert r.json()["villes"][0]["jours"][0]["ciel"] == "pluie"
    assert "- Paris : 2028-02-28 pluie 0 à 8 °C, pluie 80 %" in question.etat_du_moment(conn, JOUR)
