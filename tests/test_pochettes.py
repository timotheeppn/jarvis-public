"""Pochettes de révision : ce que Jarvis rassemble sur une matière, page Échanges.

Cours fictifs de `tests/fixtures/savoirs` et coffre Obsidian temporaire : jamais ceux de Tim.
"""

from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.cerveau import discussion
from src.services import pochettes, savoirs

EXEMPLE = Path(__file__).parent / "fixtures" / "savoirs"
H = {"Authorization": "Bearer secret"}
JOUR = dt.date(2026, 12, 18)


@pytest.fixture
def cours(tmp_path, monkeypatch, db):
    """Cours d'exemple indexés, et un coffre Obsidian avec des notes d'AI38."""
    shutil.copytree(EXEMPLE, tmp_path / "fichiers")
    monkeypatch.setenv(
        "JARVIS_SAVOIRS_DOSSIERS", f"{tmp_path / 'fichiers/Cours'}:{tmp_path / 'fichiers/Ecole'}"
    )
    savoirs.indexer()
    coffre = tmp_path / "Coffre"
    monkeypatch.setenv("JARVIS_OBSIDIAN", str(coffre / "Jarvis"))
    for note in ("Cours/AI38/Rigidbody.md", "Cours/AI38/TD/td1.md", ".obsidian/ai38.md",
                 "Cours/AI25/collisions.md"):  # fmt: skip
        (coffre / note).parent.mkdir(parents=True, exist_ok=True)
        (coffre / note).write_text("# note")
    return tmp_path


def _elements(conn, pid):
    return [
        (r["genre"], r["titre"])
        for r in conn.execute(
            "SELECT genre, titre FROM pochette_elements WHERE pochette_id = ? ORDER BY id", (pid,)
        )
    ]


def test_une_pochette_rassemble_fichiers_notes_et_echeances(cours, conn):
    conn.execute(
        "INSERT INTO taches (titre, date_echeance) VALUES ('Rendre le TD AI38', '2027-01-05')"
    )
    conn.execute("INSERT INTO taches (titre, statut) VALUES ('Vieux TD AI38', 'fait')")
    conn.execute("INSERT INTO taches (titre) VALUES ('Appeler le garage')")
    p = pochettes.regrouper(conn, "Révisions AI38", "AI38")
    assert (p["titre"], p["fichiers"], p["notes"], p["taches"]) == ("Révisions AI38", 2, 2, 1)
    assert sorted(_elements(conn, p["id"])) == [
        ("fichier", "joueur.cs"),
        ("fichier", "td1-unity.md"),
        ("note", "Rigidbody"),
        ("note", "td1"),  # .obsidian ignoré, AI25 aussi
        ("tache", "Rendre le TD AI38"),
    ]


def test_meme_titre_le_meme_jour_remplace_et_rien_trouve_ne_cree_rien(cours, conn):
    pochettes.regrouper(conn, "Révisions AI38", "AI38")
    pochettes.regrouper(conn, "révisions ai38", "AI38")  # même titre, même jour : remplacée
    assert conn.execute("SELECT count(*) FROM pochettes").fetchone()[0] == 1
    assert pochettes.regrouper(conn, "Chimie organique", "CH01")["id"] is None
    assert conn.execute("SELECT count(*) FROM pochettes").fetchone()[0] == 1


def test_la_discussion_cree_une_pochette(cours, conn):
    regrouper = {"type": "regrouper", "titre": "Révisions AI38", "valeur": "AI38"}
    rien = {"type": "regrouper", "titre": "Chimie", "valeur": "CH01"}
    assert discussion.executer(
        conn, [regrouper, rien], JOUR, dt.datetime(2026, 12, 18, 9), lambda d: []
    ) == [
        "✓ Pochette « Révisions AI38 » : 2 fichiers, 2 notes, dans Base de connaissance › Pochettes.",
        "✗ Pochette « Chimie » : rien trouvé dans tes cours, tes notes ni tes tâches.",
    ]


def test_api_lister_et_supprimer_sans_toucher_aux_fichiers(cours, conn, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    pochettes.regrouper(conn, "Révisions AI38", "AI38")
    conn.commit()
    client = TestClient(app)
    r = client.get("/api/v1/echanges", headers=H).json()
    assert r["coffre"] == "Coffre"
    (p,) = r["pochettes"]
    assert p["titre"] == "Révisions AI38" and len(p["elements"]) == 4
    fichier = next(e for e in p["elements"] if e["genre"] == "fichier")
    assert (
        client.get(f"/api/v1/savoirs/fichiers/{fichier['ref']}/contenu", headers=H).status_code
        == 200
    )
    assert client.delete(f"/api/v1/echanges/pochettes/{p['id']}", headers=H).json() == {
        "supprimee": True
    }
    assert client.delete(f"/api/v1/echanges/pochettes/{p['id']}", headers=H).status_code == 404
    assert client.get("/api/v1/echanges", headers=H).json()["pochettes"] == []
    assert (cours / "fichiers/Cours/UTC/GI03/AI38/joueur.cs").exists()
    assert (cours / "Coffre/Cours/AI38/Rigidbody.md").exists()


def test_claude_connait_les_matieres_des_cours(cours, conn):
    from src.cerveau import question

    assert "Matières de ses fichiers de cours (nombre de fichiers) : " in question.etat_du_moment(
        conn, JOUR
    )
