"""Qui utilise Jarvis : prénom et profil donnés à Claude dans ses consignes.

Jarvis a été écrit pour Tim ; un ami qui l'installe met les siens dans secrets.env (l'onboarding,
`.claude/skills/onboarding`, l'y aide) :
- `JARVIS_PRENOM` : prénom (défaut « Tim ») ;
- `JARVIS_PROFIL` : qui il est, en quelques mots (études, objectifs, projets) ;
- `JARVIS_PAGES_MASQUEES` : pages cachées des menus, par leur adresse (ex. `pilote,finances`).
"""

from __future__ import annotations

import re

from src.config import get_secret

# Profil par défaut, volontairement général : le vrai se règle dans JARVIS_PROFIL (secrets.env).
PROFIL_TIM = "étudiant, avec des objectifs d'études, de sport et un projet perso"
# Pages toujours visibles : l'accueil, la note du jour et les réglages.
PAGES_FIXES = {"", "note", "personnalisation", "systeme"}


def prenom() -> str:
    return get_secret("jarvis", "prenom", "").strip() or "Tim"


def profil() -> str:
    return get_secret("jarvis", "profil", "").strip() or PROFIL_TIM


def pages_masquees() -> list[str]:
    brut = get_secret("jarvis", "pages_masquees", "")
    return [
        s
        for s in (x.strip().strip("/").lower() for x in brut.split(","))
        if s and s not in PAGES_FIXES
    ]


def personnaliser(consigne: str) -> str:
    """Consigne de Claude avec le prénom et le profil de la personne (« %PROFIL% », « Tim »)."""
    texte = consigne.replace("%PROFIL%", profil())
    nom = prenom()
    return texte if nom == "Tim" else re.sub(r"\bTim\b", nom, texte)
