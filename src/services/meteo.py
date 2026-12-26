"""Météo des villes de la personne, par Open-Meteo (gratuit, sans compte ni clé).

Réglage `METEO_VILLES` (secrets.env, jamais dans le dépôt) : nom, latitude et longitude de chaque
ville, séparées par « ; », par exemple `METEO_VILLES=Paris 48.857 2.352; Lyon 45.758 4.835`. Sans
ce réglage, rien ne s'affiche et rien ne sort du PC. Seules ces coordonnées sont envoyées.

Les prévisions (7 jours) sont gardées en mémoire 30 min. Service injoignable : les dernières
restent affichées 6 h au plus, sans nouvel essai avant 5 min ; ensuite, la météo disparaît.
"""

from __future__ import annotations

import datetime as dt
import logging
import threading
import time

import requests

from src.config import get_secret
from src.core.tz import today_local, tz

log = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"
VILLES_MAX = 4
DELAI_S = 6
FRAICHEUR_S = 30 * 60
ESSAI_S = 5 * 60
PERIME_S = 6 * 3600
_CHAMPS = ("weather_code", "temperature_2m_min", "temperature_2m_max", "precipitation_probability_max")  # fmt: skip
# Codes WMO d'Open-Meteo, regroupés : (dernier code du groupe, mot affiché).
_CIEL = (
    (0, "soleil"), (2, "éclaircies"), (3, "couvert"), (48, "brouillard"), (55, "bruine"),
    (57, "pluie verglaçante"), (65, "pluie"), (67, "pluie verglaçante"), (77, "neige"),
    (82, "averses"), (86, "neige"), (99, "orage"),
)  # fmt: skip

_verrou = threading.Lock()
_cache: dict = {}  # villes, donnees, lu_a, essaye_a (secondes, horloge monotone)


def villes() -> list[tuple[str, float, float]]:
    """(nom, latitude, longitude) de `METEO_VILLES` ; une ville mal écrite est ignorée."""
    trouvees = []
    for morceau in get_secret("meteo", "villes").split(";"):
        if not morceau.strip():
            continue
        try:
            nom, lat, lon = morceau.strip().rsplit(maxsplit=2)
            la, lo = float(lat), float(lon)
        except ValueError:
            la = lo = float("nan")
        if -90 <= la <= 90 and -180 <= lo <= 180:
            trouvees.append((nom, la, lo))
        else:
            log.warning("Météo : une ville de METEO_VILLES est mal écrite (« Nom latitude longitude »)")  # fmt: skip
    return trouvees[:VILLES_MAX]


def ciel(code: int) -> str:
    return next((mot for dernier, mot in _CIEL if code <= dernier), "")


def lire_reponse(noms: list[str], corps: list | dict) -> list[dict]:
    """Prévisions par ville. Open-Meteo renvoie un objet pour une ville, une liste pour plusieurs."""
    lieux = corps if isinstance(corps, list) else [corps]
    resultat = []
    for nom, lieu in zip(noms, lieux, strict=True):
        d = lieu["daily"]
        jours = [
            {"date": date, "ciel": ciel(code), "min": round(mini), "max": round(maxi), "pluie_pct": pluie}
            for date, code, mini, maxi, pluie in zip(d["time"], *(d[c] for c in _CHAMPS), strict=True)
            if None not in (code, mini, maxi)
        ]  # fmt: skip
        resultat.append({"ville": nom, "jours": jours})
    return resultat


def _telecharger(lieux: list[tuple[str, float, float]]) -> list[dict]:
    r = requests.get(
        URL,
        params={
            "latitude": ",".join(str(la) for _, la, _ in lieux),
            "longitude": ",".join(str(lo) for _, _, lo in lieux),
            "daily": ",".join(_CHAMPS),
            "timezone": str(tz()),
            "forecast_days": 7,
        },
        timeout=DELAI_S,
    )
    r.raise_for_status()
    return lire_reponse([nom for nom, _, _ in lieux], r.json())


def previsions(jour: dt.date | None = None) -> list[dict]:
    """Prévisions de chaque ville à partir de `jour` (aujourd'hui) ; vide si rien à montrer."""
    lieux = villes()
    if not lieux:
        return []
    with _verrou:  # deux écrans ouverts ensemble : un seul appel
        maintenant = time.monotonic()
        if _cache.get("villes") != lieux:
            _cache.clear()
            _cache["villes"] = lieux
        frais = "lu_a" in _cache and maintenant - _cache["lu_a"] < FRAICHEUR_S
        essaye = "essaye_a" in _cache and maintenant - _cache["essaye_a"] < ESSAI_S
        if not frais and not essaye:
            _cache["essaye_a"] = maintenant
            try:
                _cache["donnees"] = _telecharger(lieux)
                _cache["lu_a"] = maintenant
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                log.warning("Météo : Open-Meteo n'a pas répondu (%s)", exc.__class__.__name__)
        if "lu_a" not in _cache or maintenant - _cache["lu_a"] > PERIME_S:
            return []
        donnees = _cache["donnees"]
    debut = (jour or today_local()).isoformat()
    a_venir = [{**v, "jours": [j for j in v["jours"] if j["date"] >= debut]} for v in donnees]
    return [v for v in a_venir if v["jours"]]


def en_texte(jour: dt.date) -> list[str]:
    """Une ligne par ville, pour la discussion avec Claude."""
    lignes = []
    for v in previsions(jour):
        jours = [
            f"{j['date']} {j['ciel']} {j['min']} à {j['max']} °C"
            + (f", pluie {j['pluie_pct']} %" if j["pluie_pct"] is not None else "")
            for j in v["jours"]
        ]
        lignes.append(f"- {v['ville']} : " + " ; ".join(jours))
    return lignes
