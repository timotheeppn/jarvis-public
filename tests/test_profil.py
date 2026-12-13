"""Prénom, profil et pages masquées : réglages d'un ami qui installe Jarvis."""

from __future__ import annotations

from src.core import profil


def test_par_defaut_jarvis_est_celui_de_tim(monkeypatch):
    for cle in ("JARVIS_PRENOM", "JARVIS_PROFIL", "JARVIS_PAGES_MASQUEES"):
        monkeypatch.setenv(cle, "")
    assert (
        profil.personnaliser("Tu aides Tim (%PROFIL%).") == f"Tu aides Tim ({profil.PROFIL_TIM})."
    )
    assert profil.pages_masquees() == []


def test_un_ami_a_son_prenom_son_profil_et_ses_pages(monkeypatch):
    monkeypatch.setenv("JARVIS_PRENOM", "Léa")
    monkeypatch.setenv("JARVIS_PROFIL", "étudiante en médecine, course à pied")
    monkeypatch.setenv("JARVIS_PAGES_MASQUEES", " Pilote, /finances ,note,, systeme")
    assert (
        profil.personnaliser("Tu aides Tim (%PROFIL%). Si Tim demande… Timothée")
        == "Tu aides Léa (étudiante en médecine, course à pied). Si Léa demande… Timothée"
    )
    # l'accueil, la note et les réglages restent toujours visibles
    assert profil.pages_masquees() == ["pilote", "finances"]


def test_config_donne_prenom_et_pages_masquees(db, monkeypatch):
    from fastapi.testclient import TestClient

    from src.api.main import app

    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setenv("JARVIS_PRENOM", "Léa")
    monkeypatch.setenv("JARVIS_PAGES_MASQUEES", "pilote")
    r = TestClient(app).get("/api/v1/config", headers={"Authorization": "Bearer secret"})
    assert (r.json()["prenom"], r.json()["pages_masquees"]) == ("Léa", ["pilote"])
