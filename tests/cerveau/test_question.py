"""« Demande à Jarvis » : contexte envoyé à Claude, choix des morceaux, route de discussion."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.cerveau import ia, question

JOUR = dt.date(2026, 12, 8)


@pytest.fixture
def claude(monkeypatch):
    etat = {
        "recu": [],
        "reponse": {
            "reponse": "Tu as décidé de garder Dawn (note du 7 déc.).",
            "sources": ["note du 7 déc."],
        },
        "erreur": None,
    }
    monkeypatch.setattr(ia, "programme", lambda: "/bin/claude-factice")

    def appeler(texte, consigne, schema, modele=ia.MODELE, delai=ia.DELAI_S):
        etat["recu"].append(texte)
        if etat["erreur"]:
            raise ia.IAIndisponible(etat["erreur"])
        return etat["reponse"]

    monkeypatch.setattr(ia, "appeler", appeler)
    return etat


def remplir(conn):
    conn.execute(
        "INSERT INTO notes_jour (date_note, texte) VALUES ('2026-12-07', 'je garde Dawn pour la boutique')"
    )
    bloc = conn.execute(
        "INSERT INTO note_blocs (date_note, ordre, texte, empreinte) VALUES ('2026-12-07', 0, 'x', 'e')"
    ).lastrowid
    conn.execute(
        "INSERT INTO propositions (bloc_id, type, titre, statut) VALUES (?, 'decision', 'Garder Dawn', 'validee')",
        (bloc,),
    )
    conn.execute(
        "INSERT INTO journal_quotidien (date_entry, notions, sommeil_min) VALUES ('2026-12-07', 'TCP en 3 phases', 420)"
    )
    conn.execute(
        "INSERT INTO taches (titre, priorite, date_echeance) VALUES ('Fiche AI05', 1, '2026-12-09')"
    )
    conn.execute(
        "INSERT INTO resumes_semaine (lundi, texte) VALUES ('2026-11-30', '## En bref\nSemaine calme.')"
    )
    conn.commit()


def test_message_contient_memoire_etat_coffre_et_historique(conn, tmp_path, monkeypatch):
    remplir(conn)
    coffre = tmp_path / "coffre"
    (coffre / "Cours" / "AI05").mkdir(parents=True)
    (coffre / ".obsidian").mkdir()
    (coffre / ".obsidian" / "cache.md").write_text("TCP secret")
    (coffre / "Cours" / "AI05" / "Pile.md").write_text(
        "---\ncours: AI05\n---\n# Pile\n## Transport\nTCP est connecté, UDP non.\n## Ethernet\nTrames et MAC.\n"
    )
    monkeypatch.setenv("JARVIS_OBSIDIAN", str(coffre / "Jarvis"))
    m = question.message(conn, "différence TCP UDP ?", JOUR, [{"de": "moi", "texte": "salut"}])
    for attendu in (
        "[note du 2026-12-07]\nje garde Dawn",
        "[décision du 2026-12-07]\nGarder Dawn",
        "notions : TCP en 3 phases",
        "P1 Fiche AI05 (échéance 2026-12-09)",
        "résumé de la semaine 2026-S49",
        "[Cours/AI05/Pile › Transport]\nTCP est connecté",
        "moi : salut",
        "<question>\ndifférence TCP UDP ?",
    ):
        assert attendu in m
    assert "Trames et MAC" not in m  # section du coffre sans rapport avec la question
    assert "TCP secret" not in m and "cours: AI05" not in m  # dossiers cachés, propriétés


def test_choisir_garde_tout_si_ca_tient_sinon_les_plus_pertinents():
    morceaux = [
        question.Morceau(f"note {i}", f"2026-12-0{i}", t)
        for i, t in enumerate(["avion pilote", "kiné genou", "pilote cadet"], 1)
    ]
    assert question.choisir(morceaux, "pilote", 1000, True) == morceaux
    gardes = question.choisir(morceaux, "pilote", 25, True)
    assert [m.source for m in gardes] == ["note 1", "note 3"]
    assert question.choisir(morceaux, "rien", 1000, False) == []


def test_repondre_et_reponse_vide(conn, claude):
    remplir(conn)
    r = question.repondre(conn, "quand ai-je décidé de garder Dawn ?", JOUR)
    assert r == {
        **claude["reponse"],
        "actions": [],
        "a_noter": "",
        "a_retenir": None,
    }  # simple question : rien à faire
    claude["reponse"] = {"reponse": "  ", "sources": []}
    with pytest.raises(ia.IAIndisponible):
        question.repondre(conn, "?", JOUR)


def test_api_discuter_niveau_2_puis_repli_niveau_1(db, conn, claude, monkeypatch):
    from src.api.main import app

    remplir(conn)
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    client, h = TestClient(app), {"Authorization": "Bearer secret"}
    corps = {
        "message": "Dawn ?",
        "historique": [{"de": "moi", "texte": "bonjour"}, {"de": "jarvis", "texte": "Salut"}],
    }
    r = client.post("/api/v1/compagnon/discuter", headers=h, json=corps).json()
    assert r["niveau"] == 2 and r["sources"] == ["note du 7 déc."] and "messages" in r
    assert "jarvis : Salut" in claude["recu"][0]
    claude["erreur"] = "délai dépassé"
    r = client.post("/api/v1/compagnon/discuter", headers=h, json=corps).json()
    assert r["niveau"] == 1 and r["reponse"].startswith(
        "Claude ne répond pas (délai dépassé). Ta demande n'a pas été faite"
    )


def test_guillemets_vides_de_claude_ne_sont_pas_du_texte(conn, monkeypatch):
    """Rien à noter : Claude renvoie parfois « "" » ; ça ne doit pas finir dans la note du jour."""
    sortie = {
        "reponse": "Je crée le projet.",
        "sources": [],
        "a_noter": '""',
        "actions": [
            {"type": "projet_financier", "titre": 'Le "grand" voyage', "champ": "« »", "id": "''"}
        ],
    }
    monkeypatch.setattr(question.ia, "appeler", lambda *a, **k: sortie)
    r = question.repondre(conn, "ajoute un projet", dt.date(2026, 12, 9))
    assert r["a_noter"] == ""
    assert r["actions"] == [
        {"type": "projet_financier", "titre": 'Le "grand" voyage', "champ": "", "id": ""}
    ]
    for vide in ("()", "`", " - "):
        sortie["a_noter"] = vide
        assert question.repondre(conn, "x", dt.date(2026, 12, 9))["a_noter"] == ""
    sortie["a_noter"] = 'J\'ai fini "Dune".'
    assert question.repondre(conn, "x", dt.date(2026, 12, 9))["a_noter"] == 'J\'ai fini "Dune".'
