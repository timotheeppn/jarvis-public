"""Dictée vocale : transcription locale avec Whisper (paquet `faster-whisper`).

Tout se passe sur le PC : gratuit, hors ligne, aucune donnée envoyée à un service. Le modèle
(`small` par défaut, réglage `DICTEE_MODELE`) est téléchargé une seule fois dans
`~/.cache/huggingface` puis gardé en mémoire. `JARVIS_DICTEE=0` coupe la dictée (tests, e2e) :
l'interface cache alors le bouton micro.

Le chargement (quelques secondes, plus le téléchargement la première fois) est lancé en tâche de
fond dès que l'interface demande si la dictée est disponible, pour que la première phrase ne
l'attende pas. Une transcription à la fois : le processeur est partagé avec le reste de Jarvis.
"""

from __future__ import annotations

import importlib.util
import io
import logging
import os
import re
import threading

from src.config import get_secret

log = logging.getLogger(__name__)

TAILLE_MAX = 20 * 1024 * 1024  # largement plus que quelques minutes d'audio compressé

# Sur du bruit ou un silence, Whisper « invente » des génériques vus à l'entraînement : écartés.
FANTOMES = re.compile(
    r"sous-titr|amara\.org|merci d'avoir regardé|abonnez-vous|n'oubliez pas de vous abonner",
    re.IGNORECASE,
)
SEUIL_SANS_PAROLE = 0.6  # probabilité « pas de parole » au-delà de laquelle un segment est ignoré

_modele = None
_verrou_chargement = threading.Lock()
_verrou_transcription = threading.Lock()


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

            nom = get_secret("dictee", "modele", "small")
            log.info("Dictée : chargement du modèle Whisper %s…", nom)
            _modele = WhisperModel(nom, device="cpu", compute_type="int8")
    return _modele


def prechauffer() -> None:
    """Lance le chargement en tâche de fond s'il n'est pas déjà fait."""
    if disponible() and not pret():
        threading.Thread(target=_prechargement, daemon=True).start()


def _prechargement() -> None:
    try:
        _charger()
    except Exception:  # réseau coupé au premier téléchargement, etc. : on réessaiera à l'usage
        log.exception("Dictée : modèle Whisper non chargé")


def transcrire(audio: bytes) -> str:
    """Texte en français de l'enregistrement (webm, mp4, ogg, wav… : décodé par PyAV)."""
    if not disponible():
        raise DicteeIndisponible("Dictée indisponible sur ce Jarvis.")
    if not audio:
        raise DicteeImpossible("Enregistrement vide.")
    if len(audio) > TAILLE_MAX:
        raise DicteeImpossible("Enregistrement trop long.")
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
