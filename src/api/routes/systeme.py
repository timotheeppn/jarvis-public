"""Routes /api/v1 : système, dictée vocale, journal des logs et erreurs du navigateur.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from src.api.dictee_distante import lire_audio
from src.api.routes.commun import _jour
from src.cerveau import service as note_svc
from src.core import logs
from src.database.connection import db_session
from src.services import dictee as dictee_svc
from src.services import systeme as systeme_svc

router = APIRouter()


@router.get("/systeme")
def systeme() -> dict:
    """État de la base, compteurs, sauvegardes et synchronisations (lecture seule)."""
    return systeme_svc.etat()


@router.get("/systeme/machine")
def systeme_machine() -> dict:
    """Ce qui tourne sur le PC : services, ports ouverts, programmes (lecture seule)."""
    return systeme_svc.machine()


@router.post("/systeme/sauvegarde", status_code=201)
def sauvegarder() -> dict:
    """Sauvegarde vérifiée de la base, tout de suite. 500 si la copie est corrompue (rien
    n'est alors remplacé : la rotation n'a lieu qu'après une vérification réussie)."""
    nouvelle = systeme_svc.sauvegarder()
    return {**systeme_svc.etat(), "nouvelle": nouvelle}


@router.get("/dictee")
def etat_dictee() -> dict:
    """Disponibilité de la dictée. Ne charge pas le modèle : ouvrir l'app ne doit pas occuper le
    PC ; il se charge à la première dictée."""
    return {"disponible": dictee_svc.disponible(), "pret": dictee_svc.pret()}


@router.post("/dictee")
async def dicter(
    request: Request,
    note: str | None = Query(default=None, max_length=10),
    source: Literal["pc", "telephone", "tablette"] = "pc",
) -> dict:
    """Transcrit l'audio envoyé tel quel dans le corps (type `audio/*`) : {"texte": …}.

    Avec `note` (AAAA-MM-JJ ou `aujourdhui`), le texte est aussi ajouté à la note de ce jour, côté
    serveur : la réponse est alors l'état du jour, comme POST /cerveau/notes, plus `dictee` (le
    texte transcrit) ; rien entendu : {"texte": ""} et la note est inchangée. L'audio est gardé
    sur le PC avant la transcription, et celle-ci va au bout même si le navigateur abandonne.

    503 si la dictée est coupée ou Whisper absent, 422 si l'audio est vide, trop gros ou illisible.
    """
    jour = None if note is None else _jour(None if note == "aujourdhui" else note).isoformat()
    audio = await lire_audio(request)

    def dans_la_note(texte: str) -> dict:
        try:
            with db_session() as conn:
                note_svc.ajouter(conn, jour, texte, source)
        except note_svc.NoteInvalide as exc:
            raise dictee_svc.DicteeImpossible(str(exc)) from exc
        tri = note_svc.trier(jour)
        with db_session() as conn:
            return {**note_svc.etat_jour(conn, jour), "tri": tri}

    try:
        travail = dictee_svc.lancer(
            audio, request.headers.get("content-type", ""), dans_la_note if jour else None
        )
        # `shield` : si le navigateur coupe, la transcription et l'ajout à la note continuent.
        return await asyncio.shield(asyncio.wrap_future(travail))
    except dictee_svc.DicteeIndisponible as exc:
        raise HTTPException(503, str(exc)) from exc
    except dictee_svc.DicteeImpossible as exc:
        raise HTTPException(422, str(exc)) from exc


class ErreurNavigateur(BaseModel):
    """Erreur JavaScript non gérée, envoyée par la page. Textes tronqués : pas de pavé."""

    message: str = Field(max_length=500)
    page: str | None = Field(default=None, max_length=200)  # chemin de la page, sans paramètres
    source: str | None = Field(default=None, max_length=300)
    ligne: int | None = None
    colonne: int | None = None
    pile: str | None = Field(default=None, max_length=4000)


_navigateur = logging.getLogger("jarvis.navigateur")


_envois: list[float] = []  # instants des derniers envois, pour limiter le débit


MAX_ENVOIS_MINUTE = 30


@router.get("/logs")
def lire_logs(
    niveau: str | None = Query(default=None), n: int = Query(default=200, ge=1, le=1000)
) -> dict:
    """Les `n` dernières entrées du journal (200 par défaut), filtrées par niveau."""
    if niveau is not None and niveau not in logs.NIVEAUX:
        raise HTTPException(422, "Niveau inconnu (ERROR, WARNING ou INFO).")
    return {
        "fichier": str(logs.chemin()),
        "entrees": logs.lire(n, niveau),
        "commandes": systeme_svc.commandes(),
    }


@router.post("/logs/navigateur", status_code=202)
def erreur_navigateur(erreur: ErreurNavigateur) -> dict:
    """Note une erreur JavaScript du navigateur. Au plus 30 par minute (une boucle d'erreurs
    ne doit pas remplir le disque) ; au-delà, l'erreur est ignorée sans échec."""
    maintenant = time.monotonic()
    _envois[:] = [t for t in _envois if maintenant - t < 60]
    if len(_envois) >= MAX_ENVOIS_MINUTE:
        return {"note": False}
    _envois.append(maintenant)

    def une_ligne(t: str) -> str:
        return " ".join(
            t.split()
        )  # pas de retour à la ligne : pas de fausse entrée dans le journal

    ou = f" ({une_ligne(erreur.source)}:{erreur.ligne}:{erreur.colonne})" if erreur.source else ""
    _navigateur.error(
        "%s%s sur %s%s",
        une_ligne(erreur.message),
        ou,
        une_ligne(erreur.page or "?"),
        "".join(f"\n  {ligne}" for ligne in erreur.pile.splitlines()) if erreur.pile else "",
    )
    return {"note": True}
