"""API de la nouvelle interface Jarvis (Next.js) : journal, compagnon et pages par domaine.

Montée sous /api/v1 par `src/api/main.py`, protégée par le même jeton que le reste de l'API.
Les routes sont rangées par domaine dans `src/api/routes/<domaine>.py` ; ce fichier les
assemble. Une route nouvelle va dans le fichier de son domaine (ou un nouveau, ajouté ici).
L'interface Next.js l'appelle côté serveur : le jeton ne part jamais dans le navigateur.

Conventions communes à toutes les routes (les respecter en ajoutant une route) :

- **Authentification** : `require_token` (jeton Bearer comparé en temps constant) est appliqué au
  routeur entier dans `main.py` ; aucune route ici ne doit le contourner.
- **Erreurs** : saisie invalide → 422 avec un message en français lisible par l'utilisateur
  (jamais une trace technique) ; objet absent → 404 ; action impossible dans l'état courant
  (chrono déjà lancé…) → 409. Une erreur inattendue reste une 500 : on ne la masque pas.
- **Dates** : `AAAA-MM-JJ`, « aujourd'hui » = fuseau de `config/user.toml` (`core.tz`), jamais
  l'horloge UTC du serveur, lu par `commun.today_local()` / `commun.now_local()` (les tests
  remplacent l'horloge à cet endroit). Les heures stockées sont locales et naïves.
- **Écritures du journal** : toujours par fusion (lire, compléter, réécrire), car plusieurs
  écrans écrivent chacun une partie de la même ligne (journal, chrono, NLH, sport).
- **Argent** : centimes entiers de bout en bout ; un nombre à virgule est refusé.
- **Réponses** : après une écriture, on renvoie l'état complet de la page concernée, pour que
  l'interface se mette à jour sans second appel ni état local à réconcilier.
"""

from __future__ import annotations

from fastapi import APIRouter

from src.api.routes import (
    automatisations,
    concentration,
    ecole,
    finances,
    journal,
    memoire,
    meteo,
    objectifs,
    pilote,
    plan,
    projets,
    regles,
    sante,
    savoirs,
    semaine,
    sport,
    suivis,
    systeme,
)

router = APIRouter(prefix="/api/v1", tags=["jarvis"])
for domaine in (
    journal,
    objectifs,
    concentration,
    semaine,
    regles,
    sport,
    sante,
    projets,
    pilote,
    ecole,
    savoirs,
    finances,
    plan,
    meteo,
    suivis,
    automatisations,
    memoire,
    systeme,
):
    router.include_router(domaine.router)
