"""Projet pilote (fork Jarvis)."""

from __future__ import annotations

import datetime as dt

import pytest

from src.services import pilote as svc

JOUR = dt.date(2026, 12, 9)


def test_programmes_de_depart(db):
    t = svc.tableau(JOUR)
    noms = {p["nom"] for p in t["programmes"]}
    assert {"Programme Cadets Air France", "Luxair Pilot Cadet Program"} <= noms
    assert any(p["organisme"] == "Wizz Air" for p in t["programmes"])
    assert not any(p["organisme"] == "ENAC" for p in t["programmes"])
    assert len(t["parcours"]) == 5


def test_liens_utiles(db):
    titres = [lien["titre"] for lien in svc.tableau(JOUR)["liens"]]
    assert titres[0] == "Pilotest" and any("Toulon" in t for t in titres)
    lid = svc.ajouter_lien("Forum", "exemple.fr", "Autre", "")
    assert (
        next(lien for lien in svc.tableau(JOUR)["liens"] if lien["id"] == lid)["url"]
        == "https://exemple.fr"
    )
    svc.supprimer_lien(lid)
    with pytest.raises(svc.SaisieInvalide):
        svc.ajouter_lien("X", None, "Inconnue")


def test_creer_suivre_un_programme(db):
    pid = svc.creer_programme(
        {
            "nom": "Cadets X",
            "url": "exemple.fr/cadets",
            "pays": "Malte",
            "ouverture": "2027-01-10",
            "date_limite": "2027-02-01",
        }
    )
    programme = lambda: next(p for p in svc.tableau(JOUR)["programmes"] if p["id"] == pid)  # noqa: E731
    p = programme()
    assert p["url"] == "https://exemple.fr/cadets" and p["statut"] == "À surveiller"
    assert p["pays"] == "Malte"
    assert svc.changer_statut(pid, "Candidature envoyée")
    e1 = svc.ajouter_etape(pid, "Tests en ligne", "2027-01-20")
    svc.ajouter_etape(pid, "Entretien")
    svc.cocher_etape(e1, True)
    p = programme()
    assert (p["statut"], p["nb_etapes"], p["nb_faites"]) == ("Candidature envoyée", 2, 1)
    assert [e["titre"] for e in p["etapes"]] == ["Tests en ligne", "Entretien"]


@pytest.mark.parametrize(
    "valeurs",
    [
        {"nom": ""},
        {"nom": "X", "statut": "Inconnu"},
        {"nom": "X", "date_limite": "demain"},
        {"nom": "X", "ouverture": "2027-02-01", "date_limite": "2027-01-01"},
    ],
)
def test_saisies_refusees(db, valeurs):
    with pytest.raises(svc.SaisieInvalide):
        svc.creer_programme(valeurs)
