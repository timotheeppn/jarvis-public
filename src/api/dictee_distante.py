"""Service de dictée pour un PC plus puissant que celui de Jarvis (le Zenbook par exemple).

Le Jarvis du petit PC lui envoie l'audio (`DICTEE_DISTANT=http://<pc>:8590`) et reçoit le texte ;
s'il est éteint, Jarvis transcrit lui-même avec son modèle local. Ici, on prend un gros modèle et
tous les cœurs, par exemple :

    DICTEE_MODELE=large-v3-turbo DICTEE_COEURS=4 DICTEE_JETON=… \\
      env/bin/uvicorn src.api.dictee_distante:app --host <ip tailscale> --port 8590

Même jeton `DICTEE_JETON` des deux côtés. Rien d'autre que POST /transcrire : ni base, ni note.
"""

from __future__ import annotations

import hmac

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from src.config import get_secret
from src.services import dictee


async def lire_audio(request: Request) -> bytes:
    """Corps de la requête, lu par morceaux et coupé au-delà de `dictee.TAILLE_MAX` (422) : un
    envoi sans Content-Length (« chunked ») ne peut pas remplir la mémoire du petit PC."""
    if int(request.headers.get("content-length") or 0) > dictee.TAILLE_MAX:
        raise HTTPException(422, "Enregistrement trop long.")
    morceaux, taille = [], 0
    async for morceau in request.stream():
        taille += len(morceau)
        if taille > dictee.TAILLE_MAX:
            raise HTTPException(422, "Enregistrement trop long.")
        morceaux.append(morceau)
    return b"".join(morceaux)


app = FastAPI(title="Jarvis — dictée distante", docs_url=None, redoc_url=None, openapi_url=None)


@app.post("/transcrire")
async def transcrire(request: Request, authorization: str = Header(default="")) -> dict:
    """Texte de l'audio envoyé dans le corps. 401 sans le bon jeton, 422 si l'audio est illisible."""
    jeton = get_secret("dictee", "jeton")
    if not jeton or not hmac.compare_digest(authorization, f"Bearer {jeton}"):
        raise HTTPException(401, "Jeton invalide.")
    audio = await lire_audio(request)
    try:
        texte = await run_in_threadpool(
            dictee.transcrire, audio, request.headers.get("content-type", "")
        )
    except dictee.DicteeIndisponible as exc:
        raise HTTPException(503, str(exc)) from exc
    except dictee.DicteeImpossible as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"texte": texte}
