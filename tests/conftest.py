"""Fixtures partagées : base SQLite temporaire initialisée avec le vrai schéma."""

from __future__ import annotations

import shutil
import sqlite3

import pytest

from src import config
from src.database import connection


@pytest.fixture(autouse=True)
def _sans_plans_de_revisions(tmp_path_factory, monkeypatch):
    """Les tests ne lisent jamais les plans de révisions personnels (data/revisions)."""
    monkeypatch.setenv("JARVIS_REVISIONS", str(tmp_path_factory.mktemp("revisions")))
    # ni l'emploi du temps personnel (~/.config/jarvis/emploi-du-temps)
    monkeypatch.setenv("JARVIS_EDT", str(tmp_path_factory.mktemp("edt")))
    # ni le dossier Obsidian (résumés de la semaine)
    monkeypatch.setenv("JARVIS_OBSIDIAN", str(tmp_path_factory.mktemp("obsidian")))
    # ni ses dossiers de cours (Savoirs) : « : » = aucun dossier
    monkeypatch.setenv("JARVIS_SAVOIRS_DOSSIERS", ":")
    # ni ~/.config/jarvis/secrets.env : un réglage vide reste vide (profil, prénom, dossiers…)
    monkeypatch.setattr(config, "_env_file_cache", {})
    # Jamais d'appel réel à Claude depuis les tests (voir tests/cerveau/test_ia.py).
    # Les 3 documents de la méthode : jamais ceux de Tim, un dossier vide par défaut
    monkeypatch.setenv("JARVIS_METHODE", str(tmp_path_factory.mktemp("methode")))
    monkeypatch.setenv("JARVIS_IA", "0")
    # ni de Whisper (téléchargement et calcul lourds) : tests/test_dictee.py le simule
    monkeypatch.setenv("JARVIS_DICTEE", "0")


@pytest.fixture(autouse=True)
def _logs_jetables(tmp_path, monkeypatch):
    """Aucun test n'écrit dans le vrai journal (~/.local/state/jarvis/jarvis.log)."""
    monkeypatch.setenv("JARVIS_LOG_FILE", str(tmp_path / "jarvis-test.log"))


@pytest.fixture(scope="session")
def _db_modele(tmp_path_factory):
    """Base migrée une seule fois, copiée pour chaque test."""
    path = tmp_path_factory.mktemp("modele") / "modele.db"
    mp = pytest.MonkeyPatch()
    mp.setattr(connection, "DB_PATH", path)
    try:
        connection.init_db()
    finally:
        mp.undo()
    with sqlite3.connect(path) as c:
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return path


@pytest.fixture
def db(tmp_path, monkeypatch, _db_modele):
    """Chemin d'une base temporaire, migrée jusqu'à la dernière version."""
    path = tmp_path / "test.db"
    shutil.copy(_db_modele, path)
    monkeypatch.setattr(connection, "DB_PATH", path)
    return path


@pytest.fixture
def conn(db):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON;")
    yield c
    c.close()
