"""Routes /api/v1 : base de connaissance : fichiers de cours (lecture seule) et pochettes.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from src.api.routes.commun import _ou_404
from src.services import pochettes as pochettes_svc
from src.services import savoirs as savoirs_svc

router = APIRouter()


def _savoirs(action, *args):
    """Traduit les erreurs de saisie des savoirs en 422."""
    try:
        return action(*args)
    except savoirs_svc.SavoirsInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/echanges")
def echanges() -> dict:
    """Pochettes rassemblées par Jarvis (src/services/pochettes.py), la plus récente d'abord."""
    return pochettes_svc.liste()


@router.delete("/echanges/pochettes/{pochette_id}")
def supprimer_pochette(pochette_id: int) -> dict:
    """Supprime une pochette : seulement la liste de liens, jamais les fichiers."""
    return {"supprimee": _ou_404(pochettes_svc.supprimer(pochette_id) or None, "Pochette")}


@router.get("/savoirs")
def savoirs(
    racine: int | None = Query(default=None, ge=0),
    dossier: str = Query(default="", max_length=1000),
) -> dict:
    """État de l'index et contenu d'un dossier (sans `racine` : la liste des dossiers réglés)."""
    return _savoirs(savoirs_svc.tableau, racine, dossier)


@router.get("/savoirs/recherche")
def savoirs_recherche(q: str = Query(default="", max_length=200)) -> dict:
    """Recherche dans le nom, le chemin et le texte des fichiers (tous les mots requis)."""
    return {"q": q, "resultats": savoirs_svc.rechercher(q)}


@router.get("/savoirs/galaxie")
def savoirs_galaxie() -> dict:
    """Périodes, matières, notions et fichiers récents, et leurs liens (vue Galaxie de Cours)."""
    return savoirs_svc.galaxie()


@router.post("/savoirs/actualiser", status_code=202)
def savoirs_actualiser() -> dict:
    """Lance la réindexation en tâche de fond ; l'interface suit `etat.en_cours`."""
    savoirs_svc.actualiser()
    return savoirs_svc.etat()


@router.get("/savoirs/fichiers/{fichier_id}")
def savoirs_fichier(fichier_id: int) -> dict:
    """Un fichier, son aperçu texte et ses fichiers reliés."""
    f = savoirs_svc.fiche(fichier_id)
    if f is None:
        raise HTTPException(404, "Fichier introuvable")
    return f


@router.get("/savoirs/fichiers/{fichier_id}/contenu")
def savoirs_contenu(fichier_id: int, telecharger: bool = False) -> FileResponse:
    """Le fichier lui-même, en flux. Ouvert dans le navigateur seulement pour les PDF, images et
    textes (en text/plain) ; tout le reste part en téléchargement, pour qu'un HTML ou un SVG de
    cours ne s'exécute jamais dans Jarvis."""
    trouve = savoirs_svc.contenu(fichier_id, telecharger)
    if trouve is None:
        raise HTTPException(404, "Fichier introuvable (disque débranché ou fichier déplacé ?)")
    chemin, type_, nom, disposition = trouve
    entetes = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"}
    if type_ != "application/pdf":  # le lecteur PDF du navigateur ne marche pas sous « sandbox »
        entetes["Content-Security-Policy"] = "sandbox"
    return FileResponse(
        chemin,
        media_type=type_,
        filename=nom,
        content_disposition_type=disposition,
        headers=entetes,
    )
