"""Journal des logs : fichier tournant, erreurs et lenteurs de l'API, erreurs du navigateur, lecture."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from src.api import main as api_main
from src.api.routes import systeme as routes_systeme
from src.core import logs
from src.services import semaine as semaine_svc

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def fichier(tmp_path, monkeypatch):
    f = tmp_path / "jarvis.log"
    monkeypatch.setenv("JARVIS_LOG_FILE", str(f))
    logs.configurer()
    routes_systeme._envois.clear()
    return f


@pytest.fixture
def client(db, fichier, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    with TestClient(api_main.app, raise_server_exceptions=False) as c:
        yield c


def test_demarrage_note_avec_la_version_de_la_base(client, fichier):
    assert "API démarrée (base en version" in fichier.read_text(encoding="utf-8")


def test_lecture_regroupe_la_trace_et_filtre_par_niveau(fichier):
    log = logging.getLogger("jarvis.test")
    log.info("bonjour")
    try:
        raise ValueError("boum")
    except ValueError:
        log.exception("échec")
    log.warning("attention")
    entrees = logs.lire()
    assert [e["niveau"] for e in entrees] == ["INFO", "ERROR", "WARNING"]
    assert entrees[1]["source"] == "jarvis.test" and "ValueError: boum" in entrees[1]["trace"]
    assert [e["message"] for e in logs.lire(niveau="ERROR")] == ["échec"]
    assert [e["message"] for e in logs.lire(n=1)] == ["attention"]


def test_rotation_a_1_mo(fichier):
    log = logging.getLogger("jarvis.test")
    for _ in range(1200):
        log.info("x" * 1000)
    assert fichier.stat().st_size <= logs.TAILLE_MAX
    assert fichier.with_name("jarvis.log.1").exists()


def test_erreur_404_notee_sans_parametres(client, fichier):
    client.get("/api/v1/objectifs/999?secret=texte", headers=H)
    client.delete("/api/v1/taches/999?titre=perso", headers=H)
    texte = fichier.read_text(encoding="utf-8")
    assert "WARNING jarvis.api : DELETE /api/v1/taches/999 → 404" in texte
    assert "secret=texte" not in texte and "titre=perso" not in texte


def test_erreur_500_notee_avec_la_trace(client, fichier, monkeypatch):
    def casse(*_):
        raise RuntimeError("base cassée")

    monkeypatch.setattr(semaine_svc, "etat", casse)
    r = client.get("/api/v1/semaine", headers=H)
    assert r.status_code == 500
    (e,) = logs.lire(niveau="ERROR")
    assert e["message"].startswith("GET /api/v1/semaine → 500")
    assert "RuntimeError: base cassée" in e["trace"]


def test_requete_lente_notee(client, fichier, monkeypatch):
    monkeypatch.setattr(api_main, "SEUIL_LENT_S", 0.0)
    client.get("/api/health")
    assert any(e["message"].startswith("Lent : GET /api/health") for e in logs.lire())


def test_dictee_jamais_notee_comme_lente(client, fichier, monkeypatch):
    monkeypatch.setattr(api_main, "SEUIL_LENT_S", 0.0)
    client.get("/api/v1/dictee", headers=H)
    assert not any("dictee" in e["message"] for e in logs.lire())


def test_messages_des_services_dans_le_meme_fichier(fichier):
    logging.getLogger("src.services.agenda").warning("Radicale injoignable")
    (e,) = logs.lire()
    assert e["source"] == "src.services.agenda" and e["message"] == "Radicale injoignable"


def test_route_logs_protegee_et_filtre(client, fichier):
    logging.getLogger("jarvis.test").error("oups")
    assert client.get("/api/v1/logs").status_code == 401
    r = client.get("/api/v1/logs?niveau=ERROR", headers=H).json()
    assert [e["message"] for e in r["entrees"]] == ["oups"]
    assert client.get("/api/v1/logs?niveau=TOUT", headers=H).status_code == 422


def test_erreur_navigateur_sur_une_ligne_et_debit_limite(client, fichier):
    corps = {
        "message": "TypeError: x is undefined\n2026-01-01 00:00:00 ERROR faux : injecté",
        "page": "/sport",
        "source": "app.js",
        "ligne": 3,
        "colonne": 7,
        "pile": "at f (app.js:3:7)\nat g (app.js:9:1)",
    }
    assert client.post("/api/v1/logs/navigateur", headers=H, json=corps).json() == {"note": True}
    (e,) = logs.lire(niveau="ERROR")
    assert e["source"] == "jarvis.navigateur" and "sur /sport" in e["message"]
    assert "faux" in e["message"] and "at g (app.js:9:1)" in e["trace"]  # pas une 2e entrée
    for _ in range(40):
        client.post("/api/v1/logs/navigateur", headers=H, json={"message": "boucle"})
    assert len(logs.lire(niveau="ERROR")) == routes_systeme.MAX_ENVOIS_MINUTE


def test_lire_sans_fichier(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_LOG_FILE", str(tmp_path / "absent.log"))
    assert logs.lire() == []
