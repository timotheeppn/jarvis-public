"""Tests de fumée : base initialisable et idempotente, résolution des secrets."""

from __future__ import annotations

import sqlite3

import pytest

from src import config
from src.database import connection


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(connection, "DB_PATH", path)
    return path


def test_init_db_creates_core_tables(tmp_db):
    connection.init_db()
    with sqlite3.connect(tmp_db) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"journal_quotidien", "taches", "notes_jour", "rendez_vous"} <= tables


def test_init_db_is_idempotent(tmp_db):
    connection.init_db()
    connection.init_db()  # migrations rejouées sans erreur


def test_db_session_commits_and_rolls_back(tmp_db):
    connection.init_db()
    with connection.db_session() as conn:
        conn.execute("INSERT INTO taches (titre) VALUES ('t')")
    with pytest.raises(RuntimeError):
        with connection.db_session() as conn:
            conn.execute("INSERT INTO taches (titre) VALUES ('u')")
            raise RuntimeError
    with connection.db_session() as conn:
        rows = [r[0] for r in conn.execute("SELECT titre FROM taches")]
    assert rows == ["t"]


@pytest.fixture
def isolated_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_ENV_FILE", str(tmp_path / "secrets.env"))
    monkeypatch.setattr(config, "_env_file_cache", None)
    monkeypatch.delenv("DEMO_TOKEN", raising=False)


def test_secret_default_when_missing(isolated_secrets):
    assert config.get_secret("demo", "token", "fallback") == "fallback"


def test_secret_from_env_file_then_environ_wins(isolated_secrets, monkeypatch):
    config.env_file_path().write_text('DEMO_TOKEN="from-file"\n', encoding="utf-8")
    assert config.get_secret("demo", "token") == "from-file"

    monkeypatch.setenv("DEMO_TOKEN", "from-env")
    assert config.get_secret("demo", "token") == "from-env"
