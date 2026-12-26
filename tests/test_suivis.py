"""Suivis libres : champs créés par Tim, par l'API et dans la discussion."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.cerveau import discussion, question, resume
from src.services import bilan, suivis

JOUR = dt.date(2026, 12, 9)
H = {"Authorization": "Bearer jeton-test"}


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("DYNASTASIS_API_TOKEN", "jeton-test")
    monkeypatch.setenv("JARVIS_API_TOKEN", "jeton-test")
    monkeypatch.setattr(commun, "today_local", lambda: JOUR)
    return TestClient(app)


def _action(type_: str, **champs) -> dict:
    vide = dict.fromkeys(("id", "titre", "date", "heure_debut", "heure_fin", "champ", "valeur"), "")
    return {"type": type_, **vide, **champs}


def _dire(conn, *actions) -> list[str]:
    maintenant = dt.datetime.combine(JOUR, dt.time(12))
    return discussion.executer(conn, list(actions), JOUR, maintenant, lambda d: [])


@pytest.mark.parametrize(
    ("genre", "unite", "brut", "attendu"),
    [
        ("nombre", None, "2,5", 2.5),
        ("nombre", None, "1 200", 1200),
        ("nombre", None, "-3", -3),
        ("nombre", "tasses", "1 tasse", 1),
        ("nombre", "tasses", "3 tasses", 3),
        ("duree", None, "1h30", 90),
        ("duree", None, "1 h 05", 65),
        ("duree", None, "2h", 120),
        ("duree", None, "45 min", 45),
        ("oui_non", None, "Oui", 1),
        ("oui_non", None, "non", 0),
    ],
)
def test_valeurs_lues(genre, unite, brut, attendu):
    s = {"nom": "X", "genre": genre, "unite": unite}
    assert suivis.lire_valeur(s, brut) == (attendu, None)


@pytest.mark.parametrize(
    ("genre", "brut"),
    [
        ("nombre", "beaucoup"),
        ("nombre", "3 à 4"),
        ("nombre", "nan"),
        ("nombre", "9" * 12),
        ("duree", "25h"),
        ("duree", "-5"),
        ("oui_non", "peut-être"),
        ("texte", "a" * 501),
    ],
)
def test_valeurs_refusees(genre, brut):
    with pytest.raises(suivis.SuiviInvalide):
        suivis.lire_valeur({"nom": "X", "genre": genre, "unite": "km"}, brut)


def test_discussion_cree_remplit_arrete_et_reprend(conn):
    creer = _action("creer_suivi", titre="Cafés", champ="nombre", valeur="tasses")
    noter = _action("noter_suivi", titre="cafes", valeur="3")
    assert _dire(conn, creer, noter) == [
        "✓ Suivi créé : Cafés (nombre). Page Journal.",
        "✓ Cafés, aujourd'hui : 3 tasses.",
    ]
    assert _dire(conn, creer, noter) == []  # renvoyés au tour suivant : rien de doublé
    ref = conn.execute("SELECT id FROM suivis").fetchone()[0]
    assert _dire(conn, _action("noter_suivi", id=f"#{ref}", valeur="4", date="2026-12-08")) == [
        "✓ Cafés, mardi 8 décembre : 4 tasses."
    ]
    assert _dire(conn, _action("arreter_suivi", id=str(ref)))[0].startswith("✓ Suivi arrêté")
    assert suivis.etat(conn, JOUR)["suivis"] == []
    assert _dire(conn, creer) == ["✓ Suivi repris : Cafés (nombre). Page Journal."]
    assert suivis.etat(conn, JOUR)["suivis"][0]["saisie"] == "3"


def test_discussion_dit_ce_qui_est_impossible(conn):
    _dire(conn, _action("creer_suivi", titre="Lecture", champ="duree"))
    refus = [
        _action("creer_suivi", champ="nombre"),
        _action("creer_suivi", titre="Humeur", champ="couleur"),
        _action("creer_suivi", titre="lecture", champ="nombre"),
        _action("noter_suivi", titre="Inconnu", valeur="3"),
        _action("noter_suivi", id="9" * 30, valeur="3"),
        _action("noter_suivi", titre="Lecture"),
        _action("noter_suivi", titre="Lecture", valeur="longtemps"),
        _action("arreter_suivi", id="999"),
    ]
    comptes = _dire(conn, *refus)
    assert len(comptes) == len(refus) and all(c.startswith("✗ Suivi") for c in comptes)
    assert conn.execute("SELECT count(*) FROM suivi_valeurs").fetchone()[0] == 0


def test_claude_voit_les_suivis(conn):
    _dire(
        conn,
        _action("creer_suivi", titre="Cafés", champ="nombre", valeur="tasses"),
        _action("noter_suivi", titre="Cafés", valeur="2"),
    )
    etat = question.etat_du_moment(conn, JOUR)
    assert "Cafés (nombre, en tasses) : aujourd'hui 2 tasses" in etat
    assert any(m.texte == "Cafés : 2 tasses" for m in question.memoire(conn))
    assert "- [2026-12-09] Cafés : 2 tasses" in resume.matiere(conn, dt.date(2026, 12, 7))


def test_nombre_de_suivis_limite(conn):
    for i in range(suivis.SUIVIS_MAX):
        suivis.creer(conn, f"S{i}", "nombre", None, JOUR)
    with pytest.raises(suivis.SuiviInvalide, match="au plus"):
        suivis.creer(conn, "De trop", "nombre", None, JOUR)


def test_api_et_bilan(client):
    def creer(nom, genre, unite=None):
        r = client.post(
            "/api/v1/suivis", json={"nom": nom, "genre": genre, "unite": unite}, headers=H
        )
        assert r.status_code == 200, r.text
        return r.json()["suivis"][-1]["id"]

    pages, medit = creer("Pages lues", "nombre", "pages"), creer("Méditation", "oui_non")
    url = "/api/v1/suivis/valeurs/2026-12-08"
    r = client.put(url, json={"valeurs": {pages: "12,5", medit: "oui"}}, headers=H)
    assert [s["saisie"] for s in r.json()["suivis"]] == ["12,5", "oui"]
    # une valeur refusée : rien n'est écrit, même pas les autres
    r = client.put(url, json={"valeurs": {pages: "20", medit: "bof"}}, headers=H)
    assert r.status_code == 422 and "oui ou non" in r.json()["detail"]
    r = client.get("/api/v1/suivis?date=2026-12-08", headers=H)
    assert r.json()["suivis"][0]["saisie"] == "12,5"
    serie = bilan.bilan("semaine", JOUR)["suivis"][0]["serie"]
    assert len(serie) == 7 and serie[-2] == {"date": "2026-12-08", "valeur": 12.5, "texte": None}
    # vide : efface
    r = client.put(url, json={"valeurs": {pages: ""}}, headers=H)
    assert [s["saisie"] for s in r.json()["suivis"]] == ["", "oui"]
    assert len(client.delete(f"/api/v1/suivis/{pages}", headers=H).json()["suivis"]) == 1
    assert client.delete(f"/api/v1/suivis/{pages}", headers=H).status_code == 404
    assert client.get("/api/v1/suivis?date=2026-02-30", headers=H).status_code == 422
    assert client.get("/api/v1/suivis").status_code in (401, 403)
