"""Sauvegarde de Jarvis : copie cohérente de la base, archive des fichiers, copie sur un 2e disque.

    python3 scripts/backup_db.py [--db chemin] [--dest dossier] [--keep 14] [--fichiers] [--copie dossier]

- **Base** : `jarvis-AAAAMMJJ-HHMMSS.db`, copie par l'API `backup` de SQLite (la base source n'est
  ouverte qu'en lecture), vérifiée (`integrity_check`) avant la rotation.
- **Fichiers** (`--fichiers`) : `jarvis-fichiers-AAAAMMJJ-HHMMSS.tar.gz`, ce que la base ne contient
  pas : le dossier des données sans la base, ses sauvegardes ni les dictées (méthode, plans de
  révision…), les réglages `~/.config/jarvis/` (secrets compris) et les agendas de Radicale.
- **Copie** (`--copie`, ou `JARVIS_SAUVEGARDES_COPIE`) : les deux fichiers sont recopiés dans ce
  dossier, par exemple sur le SSD, avec la même rotation. Un 2e disque survit à la panne du premier.

Par défaut : $JARVIS_DB ou db/jarvis.db, vers ~/.local/share/jarvis/sauvegardes/. Tout est créé en
600 (umask 077) : les archives contiennent les secrets.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import sys
import tarfile
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
# `JARVIS_SAUVEGARDES` permet aux tests de ne jamais toucher (ni faire tourner) les vraies sauvegardes.
DEFAULT_DEST = Path(
    os.environ.get("JARVIS_SAUVEGARDES")
    or Path.home() / ".local" / "share" / "jarvis" / "sauvegardes"
)
PREFIX = "jarvis-"
PREFIX_FICHIERS = "jarvis-fichiers-"
# Dans le dossier des données : ce qui est déjà sauvegardé (la base), ou temporaire et lourd.
EXCLUS = ("jarvis.db", "sauvegardes", "dictees")


def _horodatage(now: datetime | None) -> str:
    return (now or datetime.now()).strftime("%Y%m%d-%H%M%S")


def _tourner(dest: Path, motif: str, keep: int) -> None:
    """Ne garde que les `keep` fichiers les plus récents qui suivent `motif` (noms horodatés)."""
    for old in sorted(dest.glob(motif))[:-keep] if keep > 0 else []:
        old.unlink()


def backup(db: Path, dest: Path, keep: int = 14, now: datetime | None = None) -> Path:
    """Crée `jarvis-AAAAMMJJ-HHMMSS.db` dans `dest`, puis ne garde que les `keep` plus récents."""
    if not db.is_file():
        raise FileNotFoundError(f"Base introuvable : {db}")
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / f"{PREFIX}{_horodatage(now)}.db"
    partial = target.with_suffix(".db.part")
    src = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        out = sqlite3.connect(partial)
        try:
            src.backup(out)
            verdict = out.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            out.close()
    finally:
        src.close()
    if verdict != "ok":
        partial.unlink(missing_ok=True)
        raise RuntimeError(f"Copie corrompue ({verdict}) : sauvegarde abandonnée")
    partial.replace(target)
    _tourner(dest, f"{PREFIX}[0-9]*.db", keep)
    return target


def dossiers_a_archiver(db: Path) -> dict[str, Path]:
    """Nom dans l'archive → dossier, pour ceux qui existent : données (à côté de la base),
    réglages et agendas de Radicale."""
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    donnees = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    candidats = {
        "donnees": db.parent,
        "reglages": config / "jarvis",
        "radicale": donnees / "jarvis-radicale" / "collections",
    }
    return {nom: d for nom, d in candidats.items() if d.is_dir()}


def archiver(
    dossiers: dict[str, Path], dest: Path, keep: int = 14, now: datetime | None = None
) -> Path:
    """Crée `jarvis-fichiers-AAAAMMJJ-HHMMSS.tar.gz` avec `dossiers` (nom → chemin), sans la base,
    les sauvegardes ni les dictées ; puis ne garde que les `keep` plus récentes."""
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / f"{PREFIX_FICHIERS}{_horodatage(now)}.tar.gz"
    partial = target.with_name(target.name + ".part")

    def filtre(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        premier = info.name.split("/")[1] if info.name.count("/") >= 1 else ""
        if info.name.startswith("donnees/") and premier.startswith(EXCLUS):
            return None
        return info

    with tarfile.open(partial, "w:gz") as tar:
        for nom, dossier in dossiers.items():
            if dossier.is_dir():  # réglage absent (pas de Radicale…) : rien à garder
                tar.add(dossier, arcname=nom, filter=filtre)
    partial.replace(target)
    _tourner(dest, f"{PREFIX_FICHIERS}*.tar.gz", keep)
    return target


def copier(fichiers: list[Path], copie: Path, keep: int = 14) -> None:
    """Recopie les sauvegardes dans `copie` (2e disque), avec la même rotation."""
    copie.mkdir(parents=True, exist_ok=True)
    for f in fichiers:
        partiel = copie / (f.name + ".part")
        shutil.copyfile(f, partiel)
        partiel.replace(copie / f.name)
    _tourner(copie, f"{PREFIX}[0-9]*.db", keep)
    _tourner(copie, f"{PREFIX_FICHIERS}*.tar.gz", keep)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sauvegarde rotative de Jarvis.")
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(os.environ.get("JARVIS_DB") or ROOT_DIR / "db" / "jarvis.db"),
    )
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--keep", type=int, default=14, help="nombre de sauvegardes conservées")
    parser.add_argument(
        "--fichiers", action="store_true", help="archive aussi les données hors base et réglages"
    )
    parser.add_argument(
        "--copie",
        type=Path,
        default=Path(os.environ["JARVIS_SAUVEGARDES_COPIE"])
        if os.environ.get("JARVIS_SAUVEGARDES_COPIE")
        else None,
        help="2e dossier (autre disque) où recopier les sauvegardes",
    )
    args = parser.parse_args()
    os.umask(0o077)
    try:
        faits = [backup(args.db, args.dest, args.keep)]
        if args.fichiers:
            faits.append(archiver(dossiers_a_archiver(args.db), args.dest, args.keep))
        for f in faits:
            print(f"Sauvegarde : {f} ({f.stat().st_size // 1024} Ko)")
        if args.copie:
            copier(faits, args.copie, args.keep)
            print(f"Copie : {args.copie}")
    except (OSError, sqlite3.Error, RuntimeError, tarfile.TarError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
