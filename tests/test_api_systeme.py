"""API /api/v1/systeme : état de la base et sauvegarde vérifiée, sans toucher aux vraies sauvegardes."""

from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.database import connection

H = {"Authorization": "Bearer secret"}


@pytest.fixture
def client(db, monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setenv("JARVIS_SAUVEGARDES", str(tmp_path / "sauvegardes"))
    return TestClient(app)


def test_etat_de_la_base(client):
    r = client.get("/api/v1/systeme", headers=H).json()
    b = r["base"]
    assert b["version"] == b["version_attendue"] == connection.latest_version()
    assert b["integrite"] == "ok" and b["taille_ko"] > 0
    assert {c["table"] for c in r["compteurs"]} >= {"journal_quotidien", "budget_depenses"}
    assert r["sauvegardes"]["liste"] == [] and r["fuseau"]


def test_sauvegarde_dans_le_dossier_configure(client, tmp_path):
    r = client.post("/api/v1/systeme/sauvegarde", headers=H)
    assert r.status_code == 201
    nom = r.json()["nouvelle"]["nom"]
    assert nom.startswith("jarvis-") and nom.endswith(".db")
    copie = tmp_path / "sauvegardes" / nom
    assert sqlite3.connect(copie).execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert [s["nom"] for s in r.json()["sauvegardes"]["liste"]] == [nom]


def test_jeton_obligatoire(client):
    assert client.post("/api/v1/systeme/sauvegarde").status_code == 401


def test_machine_services_ports_et_programmes(client, monkeypatch):
    from src.services import systeme

    lancees = []

    def faux_run(commande, **_):
        lancees.append(commande[0])
        sortie = "PID USER\n" + "\n".join(f"{i} tim" for i in range(40))
        return type("R", (), {"stdout": sortie if commande[0] == "ps" else "ok", "stderr": ""})()

    monkeypatch.setattr(systeme.subprocess, "run", faux_run)
    r = client.get("/api/v1/systeme/machine", headers=H).json()
    assert sorted(lancees) == ["ps", "ss", "systemctl"]
    assert r["services"]["commande"] == "systemctl --user status jarvis claude-remote"
    assert r["ports"]["ok"] and r["ports"]["commande"] == "ss -ltnp"
    assert len(r["processus"]["sortie"].splitlines()) == systeme.PROCESSUS_MAX + 1
    assert r["machine"] and r["disque_go"]["total"] > 0


def test_machine_sans_systemd(client, monkeypatch):
    from src.services import systeme

    def absent(*_, **__):
        raise FileNotFoundError

    monkeypatch.setattr(systeme.subprocess, "run", absent)
    r = client.get("/api/v1/systeme/machine", headers=H).json()
    assert not r["services"]["ok"] and "Impossible" in r["services"]["sortie"]


def test_logs_donnent_les_commandes_a_copier(client, monkeypatch):
    monkeypatch.setenv("JARVIS_SSH", "tim@serveur")
    monkeypatch.setenv("JARVIS_DEV_DOSSIER", "~/dev/jarvis")
    commandes = client.get("/api/v1/logs", headers=H).json()["commandes"]
    textes = [c["commande"] for c in commandes]
    assert "cd ~/dev/jarvis && git pull && scripts/dev.sh" in textes
    assert "ssh tim@serveur 'cd ~/jarvis && scripts/mettre-a-jour.sh'" in textes
