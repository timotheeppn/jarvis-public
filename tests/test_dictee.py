"""Dictée vocale : routes et service, avec un faux modèle Whisper (jamais le vrai en test)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.services import dictee

H = {"Authorization": "Bearer secret", "Content-Type": "audio/webm"}


class FauxModele:
    def __init__(self, textes=(" Bonjour Jarvis,", " ajoute une tâche. "), erreur=None):
        self.textes, self.erreur, self.recu = textes, erreur, None

    def transcribe(self, flux, **options):
        self.recu = (flux.read(), options)

        def segments():
            if self.erreur:
                raise self.erreur
            for t in self.textes:
                bruit = isinstance(t, tuple)
                yield SimpleNamespace(
                    text=t[0] if bruit else t, no_speech_prob=0.9 if bruit else 0.1
                )

        return segments(), None


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    return TestClient(app)


@pytest.fixture
def modele(monkeypatch):
    m = FauxModele()
    monkeypatch.setenv("JARVIS_DICTEE", "1")
    monkeypatch.setattr(dictee, "_modele", m)
    return m


def test_transcription_en_francais(client, modele):
    r = client.post("/api/v1/dictee", headers=H, content=b"audio")
    assert r.status_code == 200
    assert r.json() == {"texte": "Bonjour Jarvis, ajoute une tâche."}
    audio, options = modele.recu
    assert audio == b"audio" and options["language"] == "fr"


def test_phrases_inventees_sur_du_bruit_ecartees(client, modele):
    modele.textes = (
        " Sous-titres réalisés par la communauté d'Amara.org",
        (" Merci.",),  # segment jugé « sans parole »
        " Appeler le garage.",
    )
    assert client.post("/api/v1/dictee", headers=H, content=b"a").json() == {
        "texte": "Appeler le garage."
    }


def test_etat_dictee(client, modele):
    assert client.get("/api/v1/dictee", headers=H).json() == {"disponible": True, "pret": True}


def test_dictee_coupee(client):
    assert client.get("/api/v1/dictee", headers=H).json()["disponible"] is False
    assert client.post("/api/v1/dictee", headers=H, content=b"audio").status_code == 503


def test_audio_vide_ou_illisible(client, modele):
    assert client.post("/api/v1/dictee", headers=H, content=b"").status_code == 422
    modele.erreur = ValueError("Invalid data found when processing input")
    r = client.post("/api/v1/dictee", headers=H, content=b"pas du son")
    assert r.status_code == 422 and r.json()["detail"] == "Audio illisible. Réessaie."


def test_audio_trop_gros(modele, monkeypatch):
    monkeypatch.setattr(dictee, "TAILLE_MAX", 4)
    with pytest.raises(dictee.DicteeImpossible):
        dictee.transcrire(b"12345")
