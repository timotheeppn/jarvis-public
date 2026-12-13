"""Secrets et réglages de Jarvis (jeton d'API, agenda, chemins…).

Le réglage (section, clé) correspond à la variable ``SECTION_CLE`` en majuscules, par exemple
("jarvis", "obsidian") → ``JARVIS_OBSIDIAN``. Ordre de résolution :
  1. variable d'environnement (systemd, Docker, CI) ;
  2. fichier hors dépôt (chmod 600) : $JARVIS_ENV_FILE ou ~/.config/jarvis/secrets.env ;
  3. valeur par défaut.
"""

from __future__ import annotations

import os
from pathlib import Path

_DEFAULT_ENV_FILE = Path.home() / ".config" / "jarvis" / "secrets.env"

_env_file_cache: dict[str, str] | None = None


def env_file_path() -> Path:
    return Path(os.environ.get("JARVIS_ENV_FILE") or _DEFAULT_ENV_FILE)


def _load_env_file() -> dict[str, str]:
    global _env_file_cache
    if _env_file_cache is not None:
        return _env_file_cache
    values: dict[str, str] = {}
    path = env_file_path()
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[name.strip()] = value
    _env_file_cache = values
    return values


def get_secret(section: str, key: str, default: str = "") -> str:
    """Valeur du réglage (section, clé) : environnement, puis fichier de secrets, puis `default`."""
    name = f"{section}_{key}".upper()
    return os.environ.get(name) or _load_env_file().get(name) or default
