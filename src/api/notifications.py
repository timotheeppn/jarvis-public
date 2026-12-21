"""Notifications de Jarvis (`/api/v1/notifications`) et relève des mails (`/api/v1/mails`).

Lues par l'iPhone avec Scriptable (`scripts/scriptable/jarvis-notifications.js`), par le relais web.
"""

from __future__ import annotations

import imaplib

from fastapi import APIRouter, HTTPException, Query

from src.services import mails

router = APIRouter(prefix="/api/v1")


@router.get("/notifications")
def notifications(non_lues: bool = False, limite: int = Query(30, ge=1, le=200)) -> dict:
    return mails.notifications(non_lues, limite)


@router.post("/notifications/lues")
def tout_lire() -> dict:
    return {"lues": mails.marquer_lue()}


@router.post("/notifications/{notif_id}/lue")
def lire(notif_id: int) -> dict:
    try:
        return {"lues": mails.marquer_lue(notif_id)}
    except mails.NotificationIntrouvable as exc:
        raise HTTPException(404, "Notification introuvable") from exc


@router.post("/notifications/{notif_id}/annuler")
def annuler(notif_id: int) -> dict:
    """Annule le rendez-vous ajouté depuis un mail (retiré de Jarvis et de l'agenda)."""
    try:
        return mails.annuler_rdv(notif_id)
    except mails.NotificationIntrouvable as exc:
        raise HTTPException(404, "Pas de rendez-vous à annuler") from exc


@router.post("/mails/relever")
def relever() -> dict:
    """Relève Gmail tout de suite (sinon toutes les 10 min, en tâche de fond)."""
    try:
        return dict(mails.relever())
    except (mails.MailsNonConfigures, mails.ReleveEnCours) as exc:
        raise HTTPException(409, str(exc)) from exc
    except (OSError, imaplib.IMAP4.error) as exc:  # réseau, mot de passe refusé par Gmail
        raise HTTPException(502, f"Gmail injoignable ({exc.__class__.__name__})") from exc
