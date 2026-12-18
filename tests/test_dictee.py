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
    monkeypatch.setenv("DICTEE_LIBERER_APRES", "0")  # pas de minuteur qui traîne après le test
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


def test_ouvrir_l_app_ne_charge_pas_whisper(client, monkeypatch):
    """GET /dictee répond sans charger le modèle (500 Mo, le PC est petit)."""
    monkeypatch.setenv("JARVIS_DICTEE", "1")
    monkeypatch.setattr(dictee, "disponible", lambda: True)
    monkeypatch.setattr(dictee, "_modele", None)
    monkeypatch.setattr(dictee, "_charger", lambda: pytest.fail("modèle chargé à l'ouverture"))
    assert client.get("/api/v1/dictee", headers=H).json() == {"disponible": True, "pret": False}


def test_audio_et_texte_gardes_sur_le_pc(client, modele, db):
    client.post("/api/v1/dictee", headers=H, content=b"audio")
    gardes = sorted(p.name for p in (db.parent / "dictees").iterdir())
    assert len(gardes) == 2 and gardes[0].endswith(".txt") and gardes[1].endswith(".webm")
    texte = (db.parent / "dictees" / gardes[0]).read_text(encoding="utf-8")
    assert texte == "Bonjour Jarvis, ajoute une tâche.\n"


def test_audio_garde_meme_si_illisible(client, modele, db):
    modele.erreur = ValueError("tronqué")
    assert client.post("/api/v1/dictee", headers=H, content=b"x").status_code == 422
    assert [p.suffix for p in (db.parent / "dictees").iterdir()] == [".webm"]


def test_vieux_enregistrements_oublies(db, monkeypatch):
    import datetime as dt
    import os

    vieux = dictee.garder(b"a", "audio/mp4")
    il_y_a_40_jours = vieux.stat().st_mtime - 40 * 86400
    os.utime(vieux, (il_y_a_40_jours, il_y_a_40_jours))
    recent = dictee.garder(b"b", "audio/mp4", dt.datetime(2026, 3, 2, 12))
    assert not vieux.exists() and recent.exists() and recent.name == "2026-03-02_120000_000000.m4a"


def test_dictee_ajoutee_a_la_note_du_jour(client, modele):
    r = client.post("/api/v1/dictee?note=2026-03-02&source=telephone", headers=H, content=b"audio")
    assert r.status_code == 200
    corps = r.json()
    assert corps["dictee"] == "Bonjour Jarvis, ajoute une tâche."
    assert corps["date"] == "2026-03-02" and corps["tri"] == "off"
    note = client.get("/api/v1/cerveau/notes/2026-03-02", headers=H).json()
    assert note["texte"] == "Bonjour Jarvis, ajoute une tâche."


def test_dictee_vide_rien_dans_la_note(client, modele):
    modele.textes = ()
    r = client.post("/api/v1/dictee?note=2026-03-02", headers=H, content=b"audio")
    assert r.json() == {"texte": ""}
    assert client.get("/api/v1/cerveau/notes/2026-03-02", headers=H).json()["texte"] == ""


def test_dictee_date_invalide(client, modele):
    r = client.post("/api/v1/dictee?note=demain", headers=H, content=b"audio")
    assert r.status_code == 422


# ─── PC distant (Zenbook) d'abord, modèle local en repli ─────────────


class FausseReponse:
    def __init__(self, code, corps):
        self.status_code, self.corps = code, corps

    def json(self):
        return self.corps


@pytest.fixture
def distant(monkeypatch):
    """Règle un PC distant ; `envois` garde ce que Jarvis lui a envoyé."""
    monkeypatch.setenv("DICTEE_DISTANT", "http://zenbook:8590/")
    monkeypatch.setenv("DICTEE_JETON", "jeton")
    envois = []

    def repondre(reponse):
        def post(url, data, headers, timeout):
            envois.append((url, data, headers))
            if isinstance(reponse, Exception):
                raise reponse
            return reponse

        monkeypatch.setattr(dictee.requests, "post", post)

    return envois, repondre


def test_le_pc_distant_transcrit_sans_charger_le_modele_local(client, modele, distant):
    envois, repondre = distant
    repondre(FausseReponse(200, {"texte": "Texte du Zenbook."}))
    r = client.post("/api/v1/dictee", headers=H, content=b"audio")
    assert r.json() == {"texte": "Texte du Zenbook."}
    assert modele.recu is None
    url, data, headers = envois[0]
    assert url == "http://zenbook:8590/transcrire" and data == b"audio"
    assert headers["Authorization"] == "Bearer jeton"
    assert headers["Content-Type"] == "audio/webm"


@pytest.mark.parametrize(
    "reponse",
    [dictee.requests.ConnectionError("éteint"), FausseReponse(503, {"detail": "absent"})],
)
def test_pc_distant_eteint_ou_en_panne_transcription_locale(client, modele, distant, reponse):
    distant[1](reponse)
    r = client.post("/api/v1/dictee", headers=H, content=b"audio")
    assert r.json() == {"texte": "Bonjour Jarvis, ajoute une tâche."}


def test_audio_illisible_pour_le_pc_distant(client, modele, distant):
    distant[1](FausseReponse(422, {"detail": "Audio illisible. Réessaie."}))
    r = client.post("/api/v1/dictee", headers=H, content=b"audio")
    assert r.status_code == 422 and modele.recu is None


def test_modele_libere_puis_recharge(modele, monkeypatch):
    dictee.liberer()
    assert dictee.pret() is False
    monkeypatch.setattr(dictee, "_charger", lambda: modele)
    assert dictee.transcrire(b"audio") == "Bonjour Jarvis, ajoute une tâche."


def test_minuteur_de_liberation(modele, monkeypatch):
    lances = []

    class FauxMinuteur:
        def __init__(self, secondes, action):
            self.secondes, self.action, self.daemon = secondes, action, False

        def start(self):
            lances.append(self)

        def cancel(self):
            lances.remove(self)

    monkeypatch.setattr(dictee.threading, "Timer", FauxMinuteur)
    monkeypatch.setattr(dictee, "_minuteur", None)
    monkeypatch.setenv("DICTEE_LIBERER_APRES", "5")
    dictee.transcrire(b"audio")
    dictee.transcrire(b"audio")  # le compte à rebours repart de zéro, un seul minuteur
    assert [(m.secondes, m.action) for m in lances] == [(300, dictee.liberer)]
    monkeypatch.setenv("DICTEE_LIBERER_APRES", "0")
    dictee.transcrire(b"audio")
    assert lances == []


def test_service_distant(modele, monkeypatch):
    from src.api.dictee_distante import app as distante

    c = TestClient(distante)
    monkeypatch.setenv("DICTEE_JETON", "jeton")
    assert c.post("/transcrire", content=b"audio").status_code == 401
    assert (
        c.post("/transcrire", content=b"a", headers={"Authorization": "Bearer x"}).status_code
        == 401
    )
    ok = {"Authorization": "Bearer jeton", "Content-Type": "audio/mp4"}
    assert c.post("/transcrire", content=b"audio", headers=ok).json() == {
        "texte": "Bonjour Jarvis, ajoute une tâche."
    }
    assert c.post("/transcrire", content=b"", headers=ok).status_code == 422
    monkeypatch.delenv("DICTEE_JETON")
    assert c.post("/transcrire", content=b"audio", headers=ok).status_code == 401


def test_audio_trop_gros_meme_envoye_par_morceaux(client, modele, monkeypatch):
    """Sans Content-Length (envoi « chunked »), la lecture s'arrête quand même à TAILLE_MAX."""
    monkeypatch.setattr(dictee, "TAILLE_MAX", 4)
    r = client.post("/api/v1/dictee", headers=H, content=iter([b"123", b"456"]))
    assert r.status_code == 422 and r.json()["detail"] == "Enregistrement trop long."
