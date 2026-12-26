"""Import de l'export de l'app Santé de l'iPhone dans Jarvis (règles : src/services/sante.py).

    env/bin/python scripts/import_sante.py export.zip --base chemin/jarvis.db --a-blanc
    env/bin/python scripts/import_sante.py export.zip --base chemin/jarvis.db
    env/bin/python scripts/import_sante.py --annuler --base chemin/jarvis.db

Accepte le zip ou `export.xml`. `--a-blanc` fait tout le travail puis annule la transaction : rien
n'est écrit. `--annuler` retire tout ce que les imports ont ajouté. Seuls des nombres sont affichés,
jamais une valeur mesurée. La base (`--base`, ou $JARVIS_DB) doit déjà être à jour (`init-db`).
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database import connection  # noqa: E402
from src.services import sante  # noqa: E402


class _ABlanc(Exception):
    """Sort de la transaction sans rien enregistrer."""


def _afficher(titre: str, comptes: dict) -> None:
    print(f"{titre} : " + (", ".join(f"{n} {c}" for c, n in comptes.items() if n) or "rien"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import de l'app Santé de l'iPhone.")
    parser.add_argument("export", type=Path, nargs="?", help="zip de l'export, ou export.xml")
    parser.add_argument("--base", type=Path, default=os.environ.get("JARVIS_DB"))
    parser.add_argument("--a-blanc", action="store_true", help="n'écrit rien")
    parser.add_argument("--annuler", action="store_true", help="retire tout ce qui a été importé")
    args = parser.parse_args(argv)
    if args.annuler == bool(args.export):
        parser.error("donne un export à importer, ou --annuler")
    if not args.base or not args.base.is_file():
        parser.error("base introuvable : précise --base")
    connection.DB_PATH = args.base
    try:
        export = None if args.annuler else sante.lire_export(args.export)
        if export:
            for cle, e in sante.ecarts_resumes(export).items():
                print(
                    f"Comparé aux résumés de l'iPhone, {cle} : écart médian "
                    f"{e['ecart_median_pct']} %, {e['jours_a_moins_de_5_pct']} jours sur "
                    f"{e['jours']} à moins de 5 %"
                )
            if export.ignores:
                _afficher("Ignorés", export.ignores)
        with connection.db_session(ecriture=True) as conn:
            if export:
                for nom, compte in sante.importer(conn, export).items():
                    _afficher(nom, compte)
            else:
                _afficher("Annulation", sante.annuler(conn))
            if args.a_blanc:
                raise _ABlanc
    except _ABlanc:
        print("À blanc : rien n'a été écrit.")
    except (OSError, sqlite3.Error, sante.ExportIllisible) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
