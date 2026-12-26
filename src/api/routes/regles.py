"""Routes /api/v1 : règles que Jarvis propose d'après les habitudes.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.cerveau import regles
from src.database.connection import db_session
from src.services import habitudes

router = APIRouter(prefix="/regles")


class DecisionIn(BaseModel):
    accepter: bool


@router.post("/proposees/{proposition_id}")
def decider(proposition_id: int, saisie: DecisionIn) -> dict:
    """Accepte ou refuse une règle proposée. 404 si elle n'attend plus de réponse."""
    try:
        with db_session() as conn:
            regle = habitudes.decider(conn, proposition_id, saisie.accepter)
            return {"regle": regle, "proposees": habitudes.proposees(conn)}
    except habitudes.PropositionIntrouvable as exc:
        raise HTTPException(404, str(exc)) from exc
    except regles.ReglageInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
