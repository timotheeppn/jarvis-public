from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

# Base par défaut ; `JARVIS_DB` permet d'en utiliser une autre (tests, autre machine).
DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "db" / "jarvis.db"
DB_PATH = Path(os.environ.get("JARVIS_DB") or DEFAULT_DB_PATH)
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "db" / "schema.sql"
DONNEES_PATH = Path(__file__).resolve().parents[2] / "db" / "donnees_initiales.sql"
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"


# Les migrations 001 à 033 ont été fusionnées dans schema.sql (décembre 2026) : une base existante
# doit être au moins en version 33 pour recevoir les suivantes.
VERSION_MINIMALE = 33


class BaseTropAncienne(RuntimeError):
    """Base antérieure à la fusion des migrations : la mettre à jour avec une version plus ancienne
    de Jarvis (avant la migration 034), puis revenir à celle-ci."""


def _migration_files() -> list[tuple[int, Path]]:
    """Migrations `NNN_description.sql`, triées par numéro."""
    files = []
    for path in MIGRATIONS_DIR.glob("*.sql"):
        prefix = path.name.split("_", 1)[0]
        if prefix.isdigit():
            files.append((int(prefix), path))
    return sorted(files)


def latest_version() -> int:
    """Numéro de la dernière migration disponible (version d'une base à jour)."""
    files = _migration_files()
    return files[-1][0] if files else VERSION_MINIMALE


def _apply_migration(conn: sqlite3.Connection, path: Path) -> None:
    """Exécute un fichier SQL instruction par instruction (dans la transaction en cours)."""
    buffer = ""
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            conn.execute(buffer.strip())
            buffer = ""


def _run_migrations(conn: sqlite3.Connection) -> None:
    """Applique, une par une, les migrations dont le numéro dépasse `PRAGMA user_version`.
    Une migration qui échoue est annulée et la version reste la précédente."""
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    if current < VERSION_MINIMALE:
        raise BaseTropAncienne(
            f"Base en version {current} : Jarvis sait migrer à partir de la version {VERSION_MINIMALE}."
        )
    pending = [(v, p) for v, p in _migration_files() if v > current]
    if not pending:
        return
    # Reconstruire une table impose de suspendre les clés étrangères (hors transaction).
    conn.execute("PRAGMA foreign_keys = OFF;")
    avant = len(conn.execute("PRAGMA foreign_key_check").fetchall())
    try:
        for version, path in pending:
            try:
                conn.execute("BEGIN")  # sinon un CREATE/DROP est validé tout de suite et resterait
                _apply_migration(conn, path)
                conn.execute(f"PRAGMA user_version = {version}")
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        # des orphelins antérieurs sont tolérés ; une migration ne doit pas en créer
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        if len(violations) > avant:
            raise sqlite3.IntegrityError(
                f"Clés étrangères violées par la migration : {violations[:5]}"
            )
    finally:
        conn.execute("PRAGMA foreign_keys = ON;")


def init_db() -> None:
    """Base neuve : `schema.sql` puis `donnees_initiales.sql`, version = dernière migration.
    Base existante : migrations en attente seulement."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        neuve = not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()
        if neuve:
            conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            conn.executescript(DONNEES_PATH.read_text(encoding="utf-8"))
            conn.execute(f"PRAGMA user_version = {latest_version()}")
        else:
            _run_migrations(conn)
    print(f"[DB] Initialisé : {DB_PATH}")


@contextmanager
def db_session(ecriture: bool = False):
    """Context manager transactionnel. Commite on exit, rollback on exception.

    `ecriture` : prend le verrou d'écriture dès l'ouverture. À utiliser quand on lit avant d'écrire
    (« aucune séance ouverte ? alors j'en ouvre une ») : un double appui ou un second appareil
    attend son tour au lieu de lire le même état.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        if ecriture:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
