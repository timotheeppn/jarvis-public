"""Aides partagées par les routes : date demandée, erreurs 422/404, modèles communs.

Les routes lisent l'horloge par `commun.today_local()` / `commun.now_local()` : un test la
remplace ici une seule fois pour toutes les pages."""

from __future__ import annotations

import datetime as dt

from fastapi import HTTPException
from pydantic import BaseModel, Field

from src.core.tz import now_local, today_local  # noqa: F401 (horloge des routes)
from src.services import concentration as concentration_svc
from src.services import objectifs as objectifs_svc


class SeanceIn(BaseModel):
    """Une séance de sport du journal. `categorie` est validée par le service (liste fermée
    `journal.CATEGORIES_SPORT`), pas ici : une seule source de vérité pour l'API et le terminal.
    """

    categorie: str = Field(max_length=500)
    duree_min: int | None = Field(default=None, ge=0, le=600)
    notes: str | None = Field(default=None, max_length=20_000)


class TacheMaj(BaseModel):
    """Coche ou décoche (sert aussi à annuler une suppression : restaure la tâche annulée),
    et/ou change l'échéance (« Reporter » ; null l'enlève). Seuls les champs envoyés comptent."""

    fait: bool | None = None
    date_echeance: str | None = Field(default=None, max_length=500)


class StatutProjet(BaseModel):
    statut: str = Field(max_length=500)


def _jour(valeur: str | None) -> dt.date:
    """Date demandée (`AAAA-MM-JJ`) ou aujourd'hui dans le fuseau configuré.

    Toute date illisible donne 422 avec un message lisible, jamais une 500.
    """
    if not valeur:
        return today_local()
    try:
        return dt.date.fromisoformat(valeur)
    except ValueError as exc:
        raise HTTPException(422, f"Date invalide : {valeur!r} (format AAAA-MM-JJ)") from exc


def _ou_422(fn, *args):
    """Exécute `fn` et traduit les erreurs de saisie métier en 422 (message en français)."""
    try:
        return fn(*args)
    except (objectifs_svc.ObjectifInvalide, concentration_svc.ConcentrationImpossible) as exc:
        raise HTTPException(422, str(exc)) from exc


def _ou_404(valeur, quoi: str):
    """Renvoie `valeur`, ou 404 si le service a répondu `None` (« introuvable »)."""
    if valeur is None:
        raise HTTPException(404, f"{quoi} introuvable")
    return valeur
