"""Fuseau horaire de Jarvis : `JARVIS_FUSEAU` (secrets.env ou environnement), Europe/Paris par défaut."""

from __future__ import annotations

from datetime import date, datetime
from functools import cache
from zoneinfo import ZoneInfo

from src.config import get_secret


@cache
def tz() -> ZoneInfo:
    """Fuseau horaire de l'utilisateur (nom IANA, ex. « Europe/Paris »)."""
    return ZoneInfo(get_secret("jarvis", "fuseau", "Europe/Paris") or "Europe/Paris")


def now_local() -> datetime:
    """Heure courante dans le fuseau configuré, naïve (sans tzinfo)."""
    return datetime.now(tz()).replace(tzinfo=None)


def today_local() -> date:
    """Date courante dans le fuseau configuré."""
    return datetime.now(tz()).date()
