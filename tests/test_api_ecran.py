"""API /api/v1/ecran/ouvrir : raccourcis de la bande du ScreenPad, sans lancer de navigateur."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.services import ecran

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def lances(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setenv("JARVIS_WEB_URL", "http://localhost:8530/")
    monkeypatch.setattr(ecran.shutil, "which", lambda _nom: "/usr/bin/brave-browser")
    commandes: list[list[str]] = []
    monkeypatch.setattr(ecran.subprocess, "Popen", lambda cmd, **_: commandes.append(cmd))
    return commandes


def test_ouvre_la_page_dans_le_navigateur_habituel(lances):
    r = TestClient(app).post("/api/v1/ecran/ouvrir", json={"page": "/objectifs"}, headers=H)
    assert r.status_code == 200
    assert lances == [["brave-browser", "--app=http://localhost:8530/objectifs"]]


@pytest.mark.parametrize("page", ["https://exemple.fr", "/systeme", "/objectifs;rm", ""])
def test_refuse_toute_page_hors_liste(lances, page):
    r = TestClient(app).post("/api/v1/ecran/ouvrir", json={"page": page}, headers=H)
    assert r.status_code == 422
    assert lances == []


def test_sans_brave_passe_par_xdg_open(monkeypatch):
    monkeypatch.setattr(ecran.shutil, "which", lambda _nom: None)
    monkeypatch.delenv("JARVIS_WEB_URL", raising=False)
    assert ecran.commande("/note") == ["xdg-open", "http://localhost:8520/note"]
