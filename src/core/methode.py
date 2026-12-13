"""Les 3 documents de la méthode (docs/methode/README.md) : la Boussole (où je vais),
l'Unfair Advantage (avec quoi), le PAO (comment, chaque semaine).

Documents personnels, hors du dépôt : `JARVIS_METHODE`, par défaut ~/.local/share/jarvis/methode/,
fichiers 1-boussole.md, 2-unfair-advantage.md, 3-pao.md. Un fichier absent est ignoré. Claude les
reçoit dans la discussion et le résumé de la semaine, pour aider à atteindre l'objectif.
"""

from __future__ import annotations

from pathlib import Path

from src.config import get_secret

DOCUMENTS = (
    (
        "1-boussole.md",
        "La Boussole : où je vais (objectif, chemins, limites rouges, feuille de route)",
    ),
    ("2-unfair-advantage.md", "L'Unfair Advantage : mes atouts et ce qui reste à renforcer"),
    ("3-pao.md", "Le PAO : priorités, calendrier, modes P.A.C.E., livrables datés"),
)
TAILLE_MAX = 15_000  # caractères par document envoyé à Claude


def dossier() -> Path:
    brut = get_secret("jarvis", "methode", "").strip()
    return Path(brut).expanduser() if brut else Path.home() / ".local/share/jarvis/methode"


def documents() -> list[tuple[str, str]]:
    """[(titre, texte)] des documents présents et non vides, dans l'ordre de la méthode."""
    trouves = []
    for nom, titre in DOCUMENTS:
        chemin = dossier() / nom
        try:
            texte = chemin.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            continue
        if texte:
            trouves.append((titre, texte[:TAILLE_MAX]))
    return trouves


def pour_claude() -> str:
    """Bloc <methode> à donner à Claude ; "" si aucun document."""
    docs = documents()
    if not docs:
        return ""
    corps = "\n\n".join(f"[{titre}]\n{texte}" for titre, texte in docs)
    return f"<methode>\n{corps}\n</methode>"
