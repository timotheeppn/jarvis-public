"""Jarvis — commandes en ligne.

  python main.py init-db   Crée ou met à jour la base SQLite (schéma puis migrations en attente).

L'API se lance avec `uvicorn src.api.main:app` (voir scripts/jarvis-launch.sh) et la sauvegarde
avec `scripts/backup_db.py`.
"""

from __future__ import annotations

import sys


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "init-db":
        from src.database.connection import init_db

        init_db()
        return 0
    print((__doc__ or "").strip())
    return 0 if cmd in ("", "-h", "--help", "help") else 2


if __name__ == "__main__":
    sys.exit(main())
