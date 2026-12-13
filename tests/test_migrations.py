"""Base de données : création d'une base neuve, migrations d'une base existante."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.database import connection

FIXTURE_V33 = Path(__file__).parent / "fixtures" / "schema_v33.sql"


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(connection, "DB_PATH", path)
    return path


def _version(db_path) -> int:
    with sqlite3.connect(db_path) as conn:
        return conn.execute("PRAGMA user_version").fetchone()[0]


def _forme(db_path) -> dict:
    """Structure comparable : colonnes, clés étrangères et index de chaque table, et les vues."""
    with sqlite3.connect(db_path) as c:
        out = {}
        for (t,) in c.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ):
            out[t] = (
                sorted(tuple(r[1:]) for r in c.execute(f'PRAGMA table_info("{t}")')),
                sorted(tuple(r[2:]) for r in c.execute(f'PRAGMA foreign_key_list("{t}")')),
                sorted(
                    (r[1], r[2])
                    for r in c.execute(f'PRAGMA index_list("{t}")')
                    if not r[1].startswith("sqlite_autoindex")
                ),
            )
        out["(vues)"] = sorted(
            r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'view'")
        )
    return out


def _base_v33(path) -> None:
    with sqlite3.connect(path) as conn:
        conn.executescript(FIXTURE_V33.read_text(encoding="utf-8"))
        conn.execute("PRAGMA user_version = 33")


def test_migrations_numerotees_apres_la_fusion():
    numeros = [n for n, _ in connection._migration_files()]
    assert numeros == list(
        range(connection.VERSION_MINIMALE + 1, connection.VERSION_MINIMALE + 1 + len(numeros))
    )
    assert connection.latest_version() == numeros[-1]


def test_base_neuve_a_la_derniere_version(tmp_db):
    connection.init_db()
    assert _version(tmp_db) == connection.latest_version()
    connection.init_db()  # rejouer ne change rien
    assert _version(tmp_db) == connection.latest_version()


def test_base_migree_identique_a_une_base_neuve(tmp_db, tmp_path, monkeypatch):
    """schema.sql et les migrations doivent rester d'accord : toute migration ajoutée doit être
    reportée dans schema.sql (sinon une base neuve et ta base n'ont pas la même structure)."""
    connection.init_db()
    neuve = _forme(tmp_db)
    ancienne = tmp_path / "ancienne.db"
    _base_v33(ancienne)
    with sqlite3.connect(ancienne) as conn:
        conn.execute("INSERT INTO taches (titre, statut) VALUES ('garder', 'todo')")
    monkeypatch.setattr(connection, "DB_PATH", ancienne)
    connection.init_db()
    assert _version(ancienne) == connection.latest_version()
    assert _forme(ancienne) == neuve
    with sqlite3.connect(ancienne) as conn:
        assert conn.execute("SELECT titre FROM taches").fetchall() == [("garder",)]


def test_base_trop_ancienne_refusee(tmp_db):
    with sqlite3.connect(tmp_db) as conn:
        conn.execute("CREATE TABLE semaines_audit (id INTEGER PRIMARY KEY)")
        conn.execute("PRAGMA user_version = 12")
    with pytest.raises(connection.BaseTropAncienne):
        connection.init_db()


def test_migration_en_echec_garde_la_version_precedente(tmp_db, tmp_path, monkeypatch):
    mig = tmp_path / "migrations"
    mig.mkdir()
    (mig / "034_ok.sql").write_text("CREATE TABLE a (x INTEGER);\n", encoding="utf-8")
    (mig / "035_ko.sql").write_text("CREATE TABLE b (x INTEGER);\nSELEKT 1;\n", encoding="utf-8")
    monkeypatch.setattr(connection, "MIGRATIONS_DIR", mig)
    with sqlite3.connect(tmp_db) as conn:
        conn.execute("CREATE TABLE t (x INTEGER)")
        conn.execute("PRAGMA user_version = 33")
    with sqlite3.connect(tmp_db) as conn:
        with pytest.raises(sqlite3.OperationalError):
            connection._run_migrations(conn)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 34
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "a" in tables and "b" not in tables
