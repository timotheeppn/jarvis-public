"""scripts/screenpad.py : adresse, tri des liens, choix de l'écran et installation (sans fenêtre)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

CHEMIN = Path(__file__).resolve().parents[1] / "scripts" / "screenpad.py"
spec = importlib.util.spec_from_file_location("screenpad", CHEMIN)
screenpad = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screenpad)

BASE = "https://jarvis.exemple.ts.net"


def test_adresse_garde_l_hote_et_retire_le_chemin():
    assert screenpad.adresse(f"{BASE}/ecran") == BASE
    assert screenpad.adresse("http://localhost:8530") == "http://localhost:8530"


@pytest.mark.parametrize("texte", ["", "jarvis", "file:///etc/passwd", "https://moi@exemple.fr"])
def test_adresse_invalide(texte):
    with pytest.raises(ValueError):
        screenpad.adresse(texte)


@pytest.mark.parametrize(
    ("uri", "attendu"),
    [
        (f"{BASE}/ecran", "bande"),
        (f"{BASE}/note", "navigateur"),
        ("https://autre.exemple/ecran", "navigateur"),
        ("file:///etc/passwd", "refus"),
        ("javascript:alert(1)", "refus"),
    ],
)
def test_destination_des_liens(uri, attendu):
    assert screenpad.destination(uri, BASE) == attendu


def test_reconnait_le_screenpad_quel_que_soit_le_zoom():
    assert screenpad.est_bande(1920, 515)
    assert screenpad.est_bande(1536, 412)
    assert not screenpad.est_bande(1536, 864)
    assert not screenpad.est_bande(3440, 1440)


def test_installation(tmp_path):
    fichier = screenpad.installer(BASE, tmp_path)
    contenu = fichier.read_text(encoding="utf-8")
    assert f'jarvis-screenpad/screenpad.py" {BASE}\n' in contenu
    assert (tmp_path / "jarvis-screenpad" / "screenpad.py").exists()
    assert (tmp_path / "jarvis-screenpad" / "screenpad.png").exists()
