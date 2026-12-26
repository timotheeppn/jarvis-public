"""API FastAPI de Jarvis : routes /api/v1 (interface Next.js), jeton, tâches de fond.

Lancement : `uvicorn src.api.main:app --host 127.0.0.1 --port 8521` (le lanceur le fait)
Le jeton `JARVIS_API_TOKEN` est obligatoire : sans lui, /api/* répond 503 (échec fermé).
"""

from __future__ import annotations

import hmac
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.cerveau import router as cerveau_router
from src.api.jarvis import router as jarvis_router
from src.api.notifications import router as notifications_router
from src.cerveau import automate, resume
from src.core import logs
from src.database.connection import db_session, latest_version
from src.services import agenda, banque, journee, mails, savoirs

journal = logging.getLogger("jarvis.api")
SEUIL_LENT_S = 1.0  # une requête plus longue est notée comme lente
# Lentes par nature (Whisper, Claude) : pas notées comme lentes, seulement si elles échouent.
_LENTES_PAR_NATURE = ("/api/v1/dictee", "/api/v1/cerveau/", "/api/v1/compagnon/discuter")


def require_token(authorization: str | None = Header(default=None)) -> None:
    """Vérifie le jeton Bearer de chaque appel protégé.

    Échec fermé : sans `JARVIS_API_TOKEN` côté serveur, tout est refusé (503) plutôt
    qu'ouvert. La comparaison se fait en temps constant (`hmac.compare_digest`) pour ne pas
    laisser deviner le jeton caractère par caractère (OWASP ASVS V2/V6).
    """
    expected = os.environ.get("JARVIS_API_TOKEN", "")
    if not expected:
        raise HTTPException(503, "JARVIS_API_TOKEN non configuré sur le serveur")
    given = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(401, "Jeton invalide")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Refuse de démarrer sur une base non migrée (`python main.py init-db` la met à jour).
    Le démarrage, son échec et l'arrêt sont notés dans le journal des logs."""
    logs.configurer()
    with db_session() as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version < latest_version():
        message = f"Base en version {version}, {latest_version()} attendue : lancez `python main.py init-db`."
        journal.error("Démarrage refusé. %s", message)
        raise RuntimeError(message)
    journal.info("API démarrée (base en version %s).", version)
    agenda.demarrer()  # rien si l'agenda (Radicale) n'est pas activé
    journee.demarrer(apres=agenda.signaler)  # révisions et plan du jour ; rien hors lanceur
    automate.demarrer()  # routines et relecture du soir ; rien hors lanceur
    resume.demarrer()  # résumé de la semaine, le dimanche soir ; rien hors lanceur
    savoirs.demarrer()  # index des fichiers de cours, chaque nuit ; rien hors lanceur
    mails.demarrer()  # Gmail toutes les 10 min ; rien hors lanceur ni sans MAILS_*
    banque.demarrer()  # comptes bancaires deux fois par jour ; rien hors lanceur ni sans BANQUE_*
    yield
    banque.arreter()
    mails.arreter()
    savoirs.arreter()
    resume.arreter()
    automate.arreter()
    journee.arreter()
    agenda.arreter()
    journal.info("API arrêtée.")


app = FastAPI(title="Jarvis", docs_url=None, redoc_url=None, lifespan=lifespan)

_origins = [o.strip() for o in os.environ.get("JARVIS_API_ORIGINS", "").split(",") if o.strip()]
if _origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origins,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Authorization", "Content-Type"],
    )

# Après une écriture sur les tâches (ou la note, qui en crée), l'agenda échange sans attendre.
_ECRITURES_TACHES = ("/api/v1/taches", "/api/v1/objectifs/", "/api/v1/cerveau/", "/api/v1/plan")


@app.middleware("http")
async def signaler_agenda(request: Request, call_next):
    reponse = await call_next(request)
    if (
        request.method != "GET"
        and request.url.path.startswith(_ECRITURES_TACHES)
        and reponse.status_code < 400
    ):
        agenda.signaler()
    return reponse


@app.middleware("http")
async def noter_erreurs_et_lenteurs(request: Request, call_next):
    """Note dans le journal les requêtes en erreur (4xx, 5xx avec la trace) et les lentes.

    Seuls la méthode, le chemin (sans paramètres), le statut et la durée sont notés : jamais le
    corps de la requête, qui peut contenir ce que Tim a écrit.
    """
    debut = time.perf_counter()
    try:
        reponse = await call_next(request)
    except Exception:
        duree = time.perf_counter() - debut
        journal.exception("%s %s → 500 en %.2f s", request.method, request.url.path, duree)
        raise  # la réponse 500 reste celle de Starlette ; on a seulement noté la trace
    duree = time.perf_counter() - debut
    statut = reponse.status_code
    if statut >= 500:
        journal.error("%s %s → %s en %.2f s", request.method, request.url.path, statut, duree)
    elif statut >= 400:
        journal.warning("%s %s → %s en %.2f s", request.method, request.url.path, statut, duree)
    elif duree > SEUIL_LENT_S and not request.url.path.startswith(_LENTES_PAR_NATURE):
        journal.warning("Lent : %s %s en %.2f s", request.method, request.url.path, duree)
    return reponse


@app.exception_handler(OverflowError)
async def hors_limites(request: Request, exc: OverflowError) -> JSONResponse:
    """Date hors du calendrier (an 0, an 10000) ou nombre trop grand pour la base : une saisie
    refusée (422), pas une panne."""
    return JSONResponse({"detail": "Date ou nombre hors limites."}, status_code=422)


api_deps = [Depends(require_token)]
app.include_router(jarvis_router, dependencies=api_deps)
app.include_router(cerveau_router, dependencies=api_deps)
app.include_router(notifications_router, dependencies=api_deps)


@app.get("/api/health")
def health() -> dict:
    """Sonde de vie sans jeton (lanceur, Docker, tests e2e) : ne renvoie aucune donnée."""
    return {"ok": True}
