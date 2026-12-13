"""Résumé de la semaine : matière envoyée à Claude, enregistrement, copie Obsidian, déclenchement."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.cerveau import ia, resume

LUNDI = dt.date(2026, 12, 7)


@pytest.fixture
def claude(monkeypatch):
    """Claude factice : renvoie `texte`, garde ce qu'il a reçu."""
    etat = {"recu": [], "texte": "## En bref\nBonne semaine.", "erreur": None}
    monkeypatch.setattr(ia, "programme", lambda: "/bin/claude-factice")

    def appeler(texte, consigne, schema, modele=ia.MODELE, delai=ia.DELAI_S):
        etat["recu"].append(texte)
        if etat["erreur"]:
            raise ia.IAIndisponible(etat["erreur"])
        return {"texte": etat["texte"]}

    monkeypatch.setattr(ia, "appeler", appeler)
    return etat


def remplir(conn):
    conn.execute(
        "INSERT INTO notes_jour (date_note, texte) VALUES ('2026-12-08', 'séance pompes, avancé NLH')"
    )
    conn.execute("INSERT INTO notes_jour (date_note, texte) VALUES ('2026-12-20', 'hors semaine')")
    bloc = conn.execute(
        "INSERT INTO note_blocs (date_note, ordre, texte, empreinte) VALUES ('2026-12-08', 0, 'x', 'e')"
    ).lastrowid
    conn.execute(
        "INSERT INTO propositions (bloc_id, type, titre, statut) VALUES (?, 'decision', 'Garder Dawn', 'validee')",
        (bloc,),
    )
    conn.execute(
        "INSERT INTO propositions (bloc_id, type, titre, statut) VALUES (?, 'appris', 'Le TCP', 'refusee')",
        (bloc,),
    )
    conn.execute(
        "INSERT INTO taches (titre, statut, completed_at) VALUES ('DM rendu', 'fait', '2026-12-09 10:00:00')"
    )
    conn.execute("INSERT INTO taches (titre, date_echeance) VALUES ('Fiche AI05', '2026-12-10')")
    conn.execute(
        "INSERT INTO taches (titre, date_echeance, genre) VALUES ('Final AI03', '2026-12-15', 'examen')"
    )
    conn.execute(
        "INSERT INTO journal_quotidien (date_entry, travail_redige, sommeil_min) VALUES ('2026-12-08', 'rapport', 420)"
    )
    conn.execute(
        "INSERT INTO journal_seances (date_entry, categorie, duree_min, notes) VALUES ('2026-12-09', 'Street workout', 45, '4x10 pompes')"
    )
    conn.commit()


def test_matiere_contient_les_faits_de_la_semaine_seulement(conn, monkeypatch):
    monkeypatch.setattr(resume, "now_local", lambda: dt.datetime(2026, 12, 14, 9, 0))
    assert resume.matiere(conn, LUNDI) == ""
    remplir(conn)
    m = resume.matiere(conn, LUNDI)
    for attendu in (
        "séance pompes",
        "Garder Dawn",
        "DM rendu",
        "échéance 2026-12-10 : Fiche AI05",
        "2026-12-15 : Final AI03 (examen)",
        "travail : rapport",
        "sommeil (min) : 420",
        "(vides : notions, concentration (min))",
        "Street workout 45 min : 4x10 pompes",
    ):
        assert attendu in m
    assert "hors semaine" not in m and "Le TCP" not in m  # autre semaine ; refusée
    # semaine en cours (mercredi 9) : la fiche due jeudi n'est pas encore en retard
    monkeypatch.setattr(resume, "now_local", lambda: dt.datetime(2026, 12, 9, 9, 0))
    assert "Fiche AI05" not in resume.matiere(conn, LUNDI)


def test_ecrire_enregistre_reecrit_et_copie_dans_obsidian(db, conn, claude, tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_OBSIDIAN", str(tmp_path / "coffre" / "Jarvis"))
    remplir(conn)
    r = resume.ecrire(LUNDI)
    assert r["texte"] == "## En bref\nBonne semaine." and "Garder Dawn" in claude["recu"][0]
    fichier = tmp_path / "coffre" / "Jarvis" / "Résumés" / "2026-S50.md"
    assert "semaine: 2026-S50" in fichier.read_text() and "Bonne semaine." in fichier.read_text()
    claude["texte"] = "## En bref\nMieux."
    resume.ecrire(LUNDI)
    assert resume.lire(conn, LUNDI)["texte"] == "## En bref\nMieux."
    assert "Mieux." in fichier.read_text()
    assert resume.semaines(conn) == ["2026-12-07"]


def test_ecrire_semaine_vide_ou_claude_absent(db, conn, claude):
    with pytest.raises(resume.RienAResumer):
        resume.ecrire(LUNDI)
    remplir(conn)
    claude["erreur"] = "coupé"
    with pytest.raises(ia.IAIndisponible):
        resume.ecrire(LUNDI)
    assert resume.lire(conn, LUNDI) is None


def test_quelle_semaine_resumer_automatiquement(conn):
    dimanche = dt.datetime(2026, 12, 13, 20, 5)
    assert resume.a_ecrire(conn, dimanche) == LUNDI
    assert resume.a_ecrire(conn, dt.datetime(2026, 12, 13, 19, 0)) == dt.date(2026, 11, 30)
    assert resume.a_ecrire(conn, dt.datetime(2026, 12, 14, 9, 0)) == LUNDI  # rattrapage le lundi
    conn.execute("INSERT INTO resumes_semaine (lundi, texte) VALUES ('2026-12-07', 'x')")
    assert resume.a_ecrire(conn, dimanche) is None


def test_api_resume(db, conn, claude, monkeypatch):
    from src.api.main import app

    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    client, h = TestClient(app), {"Authorization": "Bearer secret"}
    r = client.get("/api/v1/cerveau/resume?semaine=2026-12-09", headers=h).json()
    assert r["lundi"] == "2026-12-07" and r["etiquette"] == "2026-S50" and r["resume"] is None
    assert client.post("/api/v1/cerveau/resume?semaine=2026-12-09", headers=h).status_code == 422
    remplir(conn)
    r = client.post("/api/v1/cerveau/resume?semaine=2026-12-09", headers=h).json()
    assert r["resume"]["texte"].startswith("## En bref") and r["semaines"] == ["2026-12-07"]
    claude["erreur"] = "coupé"
    assert client.post("/api/v1/cerveau/resume?semaine=2026-12-09", headers=h).status_code == 503
