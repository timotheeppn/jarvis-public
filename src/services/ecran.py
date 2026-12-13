"""Raccourcis de la bande du ScreenPad (/ecran).

La bande tourne dans un profil Brave à part, en plein écran sur le ScreenPad : un lien qu'elle
ouvre elle-même arrive par-dessus elle. On demande donc au PC d'ouvrir la page dans le navigateur
habituel (même commande que scripts/jarvis-launch.sh), qui s'affiche sur l'écran principal.
"""

import os
import shutil
import subprocess

# Liste fermée : seules ces pages s'ouvrent, jamais une adresse venue de la requête.
PAGES = ("/", "/note", "/concentration", "/objectifs", "/revue")


def commande(page: str) -> list[str]:
    """Commande qui ouvre `page` de Jarvis. JARVIS_WEB_URL : adresse de l'interface (dev : 8530)."""
    if page not in PAGES:
        raise ValueError(page)
    url = os.environ.get("JARVIS_WEB_URL", "http://localhost:8520").rstrip("/") + page
    if shutil.which("brave-browser"):
        return ["brave-browser", f"--app={url}"]
    return ["xdg-open", url]


def ouvrir(page: str) -> None:
    """Lance le navigateur sans l'attendre ; ValueError si la page n'est pas dans PAGES."""
    subprocess.Popen(  # noqa: S603 (commande fixe, page en liste fermée)
        commande(page),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
