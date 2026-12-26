"""Fuseau horaire de Jarvis : `JARVIS_FUSEAU` (secrets.env ou environnement), Europe/Paris par défaut."""

from __future__ import annotations

from datetime import UTC, date, datetime
from functools import cache
from zoneinfo import ZoneInfo

from src.config import get_secret


@cache
def tz() -> ZoneInfo:
    """Fuseau horaire de l'utilisateur (nom IANA, ex. « Europe/Paris »)."""
    return ZoneInfo(get_secret("jarvis", "fuseau", "Europe/Paris") or "Europe/Paris")


def secondes_reelles(debut: datetime, fin: datetime) -> float:
    """Secondes vraiment écoulées entre deux heures locales naïves : la nuit du changement d'heure,
    1 h 30 → 3 h 30 fait 1 h au printemps. À l'automne, l'heure de 2 h à 3 h existe deux fois : une
    fin qui paraît avant le début est lue comme la seconde."""
    a = debut.replace(tzinfo=tz()).astimezone(UTC)
    b = fin.replace(tzinfo=tz(), fold=int(fin < debut)).astimezone(UTC)
    return (b - a).total_seconds()


def now_local() -> datetime:
    """Heure courante dans le fuseau configuré, naïve (sans tzinfo)."""
    return datetime.now(tz()).replace(tzinfo=None)


def today_local() -> date:
    """Date courante dans le fuseau configuré."""
    return datetime.now(tz()).date()
