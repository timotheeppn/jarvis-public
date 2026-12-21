"""Page Système de Jarvis : état de la base, sauvegardes et machine.

Lecture seule, sauf « Sauvegarder maintenant », qui réutilise `scripts/backup_db.py` (copie
cohérente par l'API `backup` de SQLite, vérifiée par `integrity_check`, puis rotation). Aucun
chemin n'est fourni par l'utilisateur : le dossier de sauvegarde vient de la configuration.
"""

from __future__ import annotations

import functools
import getpass
import importlib.util
import os
import platform
import shutil
import socket
import sqlite3
import subprocess
from pathlib import Path

from src.cerveau import regles
from src.config import get_secret
from src.core.tz import tz
from src.database import connection

# Tables affichées avec leur nombre de lignes (celles que Jarvis écrit), dans l'ordre des pages.
TABLES_JARVIS = (
    ("journal_quotidien", "Journal (jours)"),
    ("journal_seances", "Séances de sport"),
    ("objectifs", "Objectifs"),
    ("taches", "Tâches, devoirs et examens"),
    ("focus_sessions", "Sessions de concentration"),
    ("projets", "Projets"),
    ("projet_notes", "Notes de projet"),
    ("pilote_programmes", "Programmes pilote"),
    ("cours_ecole", "Cours"),
    ("budget_depenses", "Dépenses"),
)
KEEP_SAUVEGARDES = 14


def _module_sauvegarde():
    """Charge `scripts/backup_db.py` (un script, pas un paquet) pour réutiliser sa fonction."""
    chemin = Path(__file__).resolve().parents[2] / "scripts" / "backup_db.py"
    spec = importlib.util.spec_from_file_location("jarvis_backup_db", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sauvegardes(dossier: Path) -> list[dict]:
    if not dossier.is_dir():
        return []
    fichiers = sorted(dossier.glob("jarvis-*.db"), reverse=True)
    return [{"nom": f.name, "taille_ko": f.stat().st_size // 1024} for f in fichiers]


def etat() -> dict:
    """État de la base (version, taille, intégrité rapide), compteurs et sauvegardes."""
    chemin = Path(connection.DB_PATH)
    with connection.db_session() as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        verdict = conn.execute("PRAGMA quick_check").fetchone()[0]
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        compteurs = [
            {
                "table": t,
                "libelle": lib,
                "lignes": conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0],
            }
            for t, lib in TABLES_JARVIS
            if t in tables  # noms constants ci-dessus : aucune donnée utilisateur dans la requête
        ]
    dossier = _module_sauvegarde().DEFAULT_DEST
    return {
        "base": {
            "fichier": chemin.name,
            "taille_ko": chemin.stat().st_size // 1024 if chemin.exists() else 0,
            "version": version,
            "version_attendue": connection.latest_version(),
            "integrite": verdict,
        },
        "compteurs": compteurs,
        "sauvegardes": {"dossier": str(dossier), "liste": _sauvegardes(dossier)},
        "fuseau": str(tz()),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        # Règles de Jarvis (src/cerveau/regles.py) : ce que l'analyse et le plan appliquent
        "regles": [
            {"code": r.code, "nom": r.nom, "quand": r.quand, "alors": r.alors}
            for r in regles.REGLES
        ],
    }


def sauvegarder() -> dict:
    """Crée une sauvegarde vérifiée maintenant ; garde les `KEEP_SAUVEGARDES` plus récentes."""
    module = _module_sauvegarde()
    cible = module.backup(Path(connection.DB_PATH), module.DEFAULT_DEST, KEEP_SAUVEGARDES)
    return {"nom": cible.name, "taille_ko": cible.stat().st_size // 1024}


# ─── La machine : services, ports, programmes (lecture seule) ────────

SERVICES = ("jarvis", "claude-remote")
PROCESSUS_MAX = 25


def _lancer(commande: list[str], affichee: str) -> dict:
    """Lance une commande de lecture et rend sa sortie, telle qu'on la verrait au terminal.
    Commande absente ou en échec (machine sans systemd, CI) : `ok` faux, avec le message."""
    try:
        r = subprocess.run(commande, capture_output=True, text=True, timeout=5, check=False)
        sortie = (r.stdout or r.stderr).strip()
        ok = bool(r.stdout.strip())
    except (OSError, subprocess.TimeoutExpired) as exc:
        sortie, ok = f"Impossible de lancer la commande ({type(exc).__name__}).", False
    return {"commande": affichee, "sortie": sortie[:20_000], "ok": ok}


def machine() -> dict:
    """Ce qui tourne sur le PC de Jarvis : services (systemctl), ports ouverts (ss) et
    programmes les plus gourmands (ps, l'équivalent figé de htop). Seul le nom des programmes
    est montré, jamais leur ligne de commande (qui pourrait contenir un secret)."""
    charge = os.getloadavg() if hasattr(os, "getloadavg") else (0.0, 0.0, 0.0)
    disque = shutil.disk_usage(Path.home())
    memoire = {}
    if Path("/proc/meminfo").exists():
        for ligne in Path("/proc/meminfo").read_text().splitlines():
            nom, _, valeur = ligne.partition(":")
            if nom in ("MemTotal", "MemAvailable"):
                memoire[nom] = int(valeur.split()[0]) // 1024  # Mo
    processus = _lancer(
        ["ps", "-eo", "pid,user,pcpu,pmem,etime,comm", "--sort=-pcpu", "--cols=200"],
        "ps -eo pid,user,pcpu,pmem,etime,comm --sort=-pcpu   (htop, en photo)",
    )
    processus["sortie"] = "\n".join(processus["sortie"].splitlines()[: PROCESSUS_MAX + 1])
    return {
        "machine": socket.gethostname(),
        "charge": [round(c, 2) for c in charge],
        "memoire_mo": {"total": memoire.get("MemTotal"), "libre": memoire.get("MemAvailable")},
        "disque_go": {"total": disque.total // 1024**3, "libre": disque.free // 1024**3},
        "services": _lancer(
            ["systemctl", "--user", "status", "--no-pager", "--lines=0", *SERVICES],
            f"systemctl --user status {' '.join(SERVICES)}",
        ),
        "ports": _lancer(["ss", "-ltnp"], "ss -ltnp"),
        "processus": processus,
    }


def commandes() -> list[dict]:
    """Commandes à copier depuis l'ordinateur de développement (page Logs). Le PC de Jarvis
    s'appelle `JARVIS_SSH` (défaut : utilisateur@machine) et le dépôt de dev est dans
    `JARVIS_DEV_DOSSIER` (défaut ~/Projets/jarvis)."""
    ssh = get_secret("jarvis", "ssh", "") or f"{getpass.getuser()}@{socket.gethostname()}"
    dev = get_secret("jarvis", "dev_dossier", "") or "~/Projets/jarvis"
    return [
        {
            "titre": "Lancer le Jarvis de dev (puis ouvrir http://localhost:8530)",
            "commande": f"cd {dev} && git pull && scripts/dev.sh",
        },
        {
            "titre": "Rafraîchir la base de dev avec une copie de la vraie",
            "commande": f"scp {ssh}:.local/share/jarvis/jarvis.db {dev}/data/dev/jarvis.db",
        },
        {
            "titre": "Mettre le vrai Jarvis à jour (après la fusion d'une PR dans main)",
            "commande": f"ssh {ssh} 'cd ~/jarvis && scripts/mettre-a-jour.sh'",
        },
        {
            "titre": "Suivre le journal du vrai Jarvis en direct",
            "commande": f"ssh {ssh} 'tail -f ~/.local/state/jarvis/jarvis.log'",
        },
        {
            "titre": "Voir ce qui tourne sur le PC de Jarvis (q pour quitter)",
            "commande": f"ssh -t {ssh} htop",
        },
    ]


RACINE = Path(__file__).resolve().parents[2]


@functools.cache  # le code ne change qu'à la relance (mettre-a-jour.sh)
def _historique_git() -> list[str]:
    """Derniers commits du code qui tourne : « 9c70128 2026-12-15 fix(mails): … ». Vide sans git."""
    try:
        sortie = subprocess.run(
            ["git", "-C", str(RACINE), "log", "-8", "--format=%h %cs %s"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [ligne for ligne in sortie.splitlines() if ligne.strip()]


def _plan_audit() -> str:
    """Section « Plan d'action » du dernier audit (docs/AUDIT-*.md) : lots faits ([x]) et restants."""
    audits = sorted((RACINE / "docs").glob("AUDIT-*.md"))
    if not audits:
        return ""
    texte = audits[-1].read_text(encoding="utf-8")
    debut = texte.find("Plan d'action")
    if debut < 0:
        return ""
    return f"{audits[-1].name} :\n" + texte[texte.find("\n", debut) + 1 :].strip()[:4000]


def pour_claude(conn: sqlite3.Connection) -> str:
    """Ce que Jarvis sait de lui-même, pour la discussion : version, nouveautés, base, audit."""
    lignes = []
    commits = _historique_git()
    if commits:
        lignes.append(f"Version qui tourne : commit {commits[0]}")
        lignes.append("Derniers changements (du plus récent) :")
        lignes += [f"- {c}" for c in commits]
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    lignes.append(f"Base : schéma {version} (attendu {connection.latest_version()}).")
    if plan := _plan_audit():
        lignes.append("Plan de l'audit ([x] = fait, sans case ou [ ] = reste à faire) :")
        lignes.append(plan)
    return "\n".join(lignes)
