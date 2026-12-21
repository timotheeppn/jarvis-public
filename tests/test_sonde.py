"""scripts/sonde.sh : relance de Jarvis, place disque et ping healthchecks.io (serveurs factices)."""

from __future__ import annotations

import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SONDE = Path(__file__).resolve().parents[1] / "scripts" / "sonde.sh"


class _Serveur:
    """Petit serveur HTTP : répond `code` à tout et garde (chemin, corps) des requêtes reçues."""

    def __init__(self, code: int = 200):
        self.code = code
        self.recues: list[tuple[str, str]] = []
        serveur = self

        class Gestion(BaseHTTPRequestHandler):
            def _repondre(self):
                longueur = int(self.headers.get("content-length") or 0)
                serveur.recues.append((self.path, self.rfile.read(longueur).decode()))
                self.send_response(serveur.code)
                self.end_headers()

            do_GET = do_POST = _repondre

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Gestion)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def fermer(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def serveurs():
    jarvis, hc = _Serveur(), _Serveur()
    yield jarvis, hc
    jarvis.fermer()
    hc.fermer()


def _sonder(tmp_path, jarvis_url, hc_url, **env):
    lanceur = tmp_path / "lanceur.sh"
    lanceur.write_text(f'#!/bin/sh\necho "$@" >> {tmp_path}/relances\n')
    lanceur.chmod(0o755)
    base = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path),
        "XDG_STATE_HOME": str(tmp_path / "etat"),
        "JARVIS_ENV_FILE": str(tmp_path / "secrets.env"),
        "JARVIS_SONDE_API": jarvis_url,
        "JARVIS_SONDE_WEB": jarvis_url,
        "JARVIS_SONDE_LANCEUR": str(lanceur),
        "JARVIS_HEALTHCHECKS_URL": hc_url,
    }
    return subprocess.run(
        ["bash", str(SONDE)], env={**base, **env}, capture_output=True, text=True, timeout=60
    )


def test_tout_va_bien_ping_de_succes(tmp_path, serveurs):
    jarvis, hc = serveurs
    r = _sonder(tmp_path, jarvis.url, hc.url + "/abc")
    assert r.returncode == 0, r.stderr
    assert hc.recues == [("/abc", "ok")]
    assert not (tmp_path / "relances").exists()


def test_jarvis_tombe_relance_puis_alerte(tmp_path, serveurs):
    _, hc = serveurs
    r = _sonder(tmp_path, "http://127.0.0.1:9", hc.url + "/abc")  # port fermé : Jarvis absent
    assert r.returncode == 1
    assert (tmp_path / "relances").read_text().strip() == "serveur"
    chemin, corps = hc.recues[0]
    assert chemin == "/abc/fail" and "ne répond pas" in corps


def test_pas_de_relance_pendant_une_mise_a_jour(tmp_path, serveurs):
    _, hc = serveurs
    (tmp_path / "etat" / "jarvis").mkdir(parents=True)
    (tmp_path / "etat" / "jarvis" / "maj-en-cours").touch()
    r = _sonder(tmp_path, "http://127.0.0.1:9", hc.url)
    assert r.returncode == 0
    assert not (tmp_path / "relances").exists()
    assert "mise à jour en cours" in hc.recues[0][1]


def test_disque_plein_alerte(tmp_path, serveurs):
    jarvis, hc = serveurs
    r = _sonder(tmp_path, jarvis.url, hc.url, JARVIS_DISQUE_MAX_PCT="0")
    assert r.returncode == 1
    assert hc.recues[0][0] == "/fail" and "disque / plein" in hc.recues[0][1]


def test_disque_non_monte_et_url_lue_dans_les_secrets(tmp_path, serveurs):
    jarvis, hc = serveurs
    (tmp_path / "secrets.env").write_text(
        f"JARVIS_HEALTHCHECKS_URL={hc.url}/s\nJARVIS_DISQUES=/nulle/part\n"
    )
    r = _sonder(tmp_path, jarvis.url, "")
    assert r.returncode == 1
    assert hc.recues[0][0] == "/s/fail" and "disque non monté : /nulle/part" in hc.recues[0][1]
