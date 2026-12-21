"""Dictée vocale : transcription locale avec Whisper (paquet `faster-whisper`).

Tout se passe sur le PC : gratuit, hors ligne, aucune donnée envoyée à un service. Le modèle
(`base` par défaut, réglage `DICTEE_MODELE`) est téléchargé une seule fois dans
`~/.cache/huggingface` puis gardé en mémoire. `JARVIS_DICTEE=0` coupe la dictée (tests, e2e) :
l'interface cache alors le bouton micro.

Le PC de Jarvis est petit (2 cœurs, 4 Go) : le modèle n'est chargé qu'à la première dictée, pas
à l'ouverture de l'app, ne calcule que sur un cœur (`DICTEE_COEURS`), pour que l'API reste
disponible, et quitte la mémoire après `DICTEE_LIBERER_APRES` minutes sans dictée (5 par défaut,
0 = jamais). Une transcription à la fois, dans un fil à part : si le téléphone se met en veille
pendant le calcul, la dictée va quand même au bout.

Un PC plus puissant peut transcrire à sa place avec un plus gros modèle : `DICTEE_DISTANT` donne
l'adresse de son service (`src/api/dictee_distante.py`, jeton `DICTEE_JETON`). S'il est éteint ou
ne répond pas, la dictée se fait ici, avec le modèle local.

Rien ne se perd : chaque enregistrement est gardé avant d'être transcrit (`dossier()`, à côté de
la base), avec son texte ensuite, pendant `JOURS_GARDES` jours.
"""

from __future__ import annotations

import ctypes
import datetime as dt
import gc
import importlib.util
import io
import logging
import os
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import requests

from src.config import get_secret
from src.core.tz import now_local
from src.database import connection

log = logging.getLogger(__name__)

TAILLE_MAX = 20 * 1024 * 1024  # largement plus que quelques minutes d'audio compressé

# Sur du bruit ou un silence, Whisper « invente » des génériques vus à l'entraînement : écartés.
FANTOMES = re.compile(
    r"sous-titr|amara\.org|merci d'avoir regardé|abonnez-vous|n'oubliez pas de vous abonner",
    re.IGNORECASE,
)
SEUIL_SANS_PAROLE = 0.6  # probabilité « pas de parole » au-delà de laquelle un segment est ignoré
JOURS_GARDES = 30
EXTENSIONS = {"audio/webm": "webm", "audio/mp4": "m4a", "audio/ogg": "ogg", "audio/wav": "wav"}

_modele = None
_minuteur: threading.Timer | None = None
_verrou_chargement = threading.Lock()
_verrou_transcription = threading.Lock()
# Un seul fil de calcul : les dictées passent l'une après l'autre, et un appel abandonné par le
# navigateur (téléphone en veille, réseau coupé) va quand même au bout.
_atelier = ThreadPoolExecutor(max_workers=1, thread_name_prefix="dictee")


class DicteeImpossible(ValueError):
    """Audio vide, trop gros ou illisible : 422 côté API."""


class DicteeIndisponible(RuntimeError):
    """Dictée coupée ou paquet absent : 503 côté API."""


def disponible() -> bool:
    """Vrai si la dictée est activée et `faster-whisper` installé (sans charger le modèle)."""
    return (
        os.environ.get("JARVIS_DICTEE", "1") != "0"
        and importlib.util.find_spec("faster_whisper") is not None
    )


def pret() -> bool:
    """Vrai si le modèle est déjà en mémoire."""
    return _modele is not None


def _charger():
    """Charge le modèle une seule fois (int8 sur processeur : pas de carte graphique)."""
    global _modele
    with _verrou_chargement:
        if _modele is None:
            from faster_whisper import WhisperModel

            nom = get_secret("dictee", "modele", "base")
            # Un seul cœur par défaut : l'autre reste à l'API et à l'interface.
            coeurs = int(get_secret("dictee", "coeurs", "1"))
            log.info("Dictée : chargement du modèle Whisper %s…", nom)
            _modele = WhisperModel(nom, device="cpu", compute_type="int8", cpu_threads=coeurs)
    return _modele


def liberer() -> None:
    """Sort le modèle de la mémoire (il se rechargera à la dictée suivante)."""
    global _modele
    with _verrou_chargement, _verrou_transcription:
        if _modele is None:
            return
        _modele = None
        gc.collect()
        try:  # rend au système la mémoire libérée par Python (glibc seulement)
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except (OSError, AttributeError):
            pass
        log.info("Dictée : modèle Whisper libéré (pas de dictée depuis un moment).")


def _liberer_plus_tard() -> None:
    """(Re)lance le compte à rebours avant `liberer()` ; 0 minute = garder le modèle."""
    global _minuteur
    minutes = float(get_secret("dictee", "liberer_apres", "5"))
    if _minuteur is not None:
        _minuteur.cancel()
    if minutes <= 0:
        return
    _minuteur = threading.Timer(minutes * 60, liberer)
    _minuteur.daemon = True
    _minuteur.start()


def dossier() -> Path:
    """Dossier des enregistrements gardés : `JARVIS_DICTEES`, sinon `dictees/` à côté de la base."""
    return Path(os.environ.get("JARVIS_DICTEES") or Path(connection.DB_PATH).parent / "dictees")


def garder(audio: bytes, type_audio: str = "", maintenant: dt.datetime | None = None) -> Path:
    """Écrit l'enregistrement sur le disque avant toute transcription et oublie les anciens."""
    d = dossier()
    d.mkdir(parents=True, exist_ok=True)
    quand = maintenant or now_local()
    ext = EXTENSIONS.get(type_audio.split(";")[0].strip().lower(), "audio")
    chemin = d / f"{quand:%Y-%m-%d_%H%M%S_%f}.{ext}"
    chemin.write_bytes(audio)
    limite = time.time() - JOURS_GARDES * 86400
    for vieux in d.iterdir():
        if vieux.is_file() and vieux.stat().st_mtime < limite:
            vieux.unlink(missing_ok=True)
    return chemin


def lancer(audio: bytes, type_audio: str = "", apres=None) -> Future:
    """Garde l'audio, puis le transcrit dans le fil de la dictée ; `apres(texte)` (facultatif)
    s'exécute dans ce même fil, par exemple pour ajouter le texte à la note du jour.

    Le résultat du `Future` : {"texte": …}, ou, avec `apres` et un texte non vide, ce que renvoie
    `apres` plus {"dictee": texte}. Les erreurs
    (`DicteeImpossible`, `DicteeIndisponible`) remontent par le `Future`."""
    if not disponible():
        raise DicteeIndisponible("Dictée indisponible sur ce Jarvis.")
    if not audio:
        raise DicteeImpossible("Enregistrement vide.")
    if len(audio) > TAILLE_MAX:
        raise DicteeImpossible("Enregistrement trop long.")
    chemin = garder(audio, type_audio)

    def travail() -> dict:
        texte = transcrire(audio, type_audio)
        chemin.with_suffix(".txt").write_text(texte + "\n", encoding="utf-8")
        if apres is not None and texte:
            return {**apres(texte), "dictee": texte}
        return {"texte": texte}

    return _atelier.submit(travail)


def transcrire(audio: bytes, type_audio: str = "") -> str:
    """Texte en français de l'enregistrement (webm, mp4, ogg, wav… : décodé par PyAV) : par le PC
    distant s'il répond, sinon ici."""
    if not disponible():
        raise DicteeIndisponible("Dictée indisponible sur ce Jarvis.")
    if not audio:
        raise DicteeImpossible("Enregistrement vide.")
    if len(audio) > TAILLE_MAX:
        raise DicteeImpossible("Enregistrement trop long.")
    texte = _transcrire_ailleurs(audio, type_audio)
    if texte is not None:
        return texte
    try:
        return _transcrire_ici(audio)
    finally:
        _liberer_plus_tard()


def _transcrire_ailleurs(audio: bytes, type_audio: str) -> str | None:
    """Texte transcrit par le PC distant (`DICTEE_DISTANT`), ou None s'il n'est pas réglé,
    éteint ou en panne. Un audio illisible là-bas l'est aussi ici : 422 tout de suite."""
    adresse = get_secret("dictee", "distant")
    if not adresse:
        return None
    try:
        r = requests.post(
            adresse.rstrip("/") + "/transcrire",
            data=audio,
            headers={
                "Content-Type": type_audio or "application/octet-stream",
                "Authorization": f"Bearer {get_secret('dictee', 'jeton')}",
            },
            timeout=(3, 300),  # 3 s pour le joindre (éteint : on n'attend pas), 5 min de calcul
        )
    except requests.RequestException as exc:
        log.info("Dictée : PC distant injoignable (%s), transcription locale.", exc)
        return None
    if r.status_code == 422:
        raise DicteeImpossible(r.json().get("detail") or "Audio illisible. Réessaie.")
    if r.status_code != 200:
        log.warning("Dictée : PC distant en erreur %s, transcription locale.", r.status_code)
        return None
    return r.json()["texte"]


def _transcrire_ici(audio: bytes) -> str:
    """Transcription avec le modèle Whisper de ce PC."""
    modele = _charger()
    with _verrou_transcription:
        try:
            segments, _ = modele.transcribe(
                io.BytesIO(audio),
                language="fr",
                vad_filter=True,
                condition_on_previous_text=False,  # limite les répétitions en boucle
            )
            return " ".join(
                s.text.strip()
                for s in segments
                if s.no_speech_prob < SEUIL_SANS_PAROLE and not FANTOMES.search(s.text)
            ).strip()
        except Exception as exc:  # format inconnu ou fichier tronqué : erreurs de PyAV variées
            log.warning("Dictée : audio illisible (%s)", exc)
            raise DicteeImpossible("Audio illisible. Réessaie.") from exc
