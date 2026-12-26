"""Routes /api/v1 : journal du jour, compagnon et discussion, cartes de l'accueil.

Conventions : voir `src/api/jarvis.py`."""

from __future__ import annotations

import datetime as dt
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.routes import commun
from src.api.routes.commun import SeanceIn, _jour
from src.cerveau import discussion, ia
from src.cerveau import question as question_svc
from src.cerveau import service as note_svc
from src.core import profil
from src.database.connection import db_session
from src.jarvis import compagnon, donnees
from src.services import accueil as accueil_svc
from src.services import apprentissage
from src.services import journal as journal_svc
from src.services import journee as journee_svc

router = APIRouter()


class JournalIn(BaseModel):
    """Saisie partielle du journal du jour.

    Contrat : seuls les champs présents dans la requête sont modifiés (fusion côté serveur) ;
    un champ envoyé à `null` est effacé. `seances` absent = garder les séances existantes,
    `seances: []` = les supprimer toutes.
    """

    travail_redige: str | None = Field(default=None, max_length=20_000)
    notions: str | None = Field(default=None, max_length=20_000)
    focus_min: int | None = Field(default=None, ge=0, le=1440)
    ecran_min: int | None = Field(default=None, ge=0, le=1440)
    poids_kg: float | None = None
    nlh_avancement: str | None = Field(default=None, max_length=20_000)
    nlh_pct: int | None = Field(default=None, ge=0, le=100)
    coucher: str | None = Field(default=None, max_length=500)
    lever: str | None = Field(default=None, max_length=500)
    sans_sport: bool | None = None  # « pas de sport aujourd'hui » (jour de repos déclaré)
    seances: list[SeanceIn] | None = None  # None = garder les séances déjà saisies


class EchangeIn(BaseModel):
    de: Literal["moi", "jarvis"]
    texte: str = Field(max_length=4000)


class QuestionIn(BaseModel):
    """Question libre au compagnon ; 2000 caractères au plus. `historique` : derniers échanges de
    la discussion (6 au plus servent), pour les questions de suite (« et la semaine d'avant ? »)."""

    message: str = Field(min_length=1, max_length=2000)
    historique: list[EchangeIn] = Field(default_factory=list, max_length=20)
    source: Literal["pc", "telephone", "tablette"] = "pc"  # appareil, pour la note du jour


def _messages(jour: dt.date) -> list[compagnon.Message]:
    """Messages du compagnon pour `jour`.

    Pour un autre jour que aujourd'hui, on se place à midi : les règles « du soir »
    (bilan non rempli) ne doivent pas se déclencher en consultant le passé.
    """
    maintenant = commun.now_local()
    if maintenant.date() != jour:  # un autre jour : on regarde ce jour-là à midi
        maintenant = dt.datetime.combine(jour, dt.time(12))
    return compagnon.messages(donnees.charger(jour), maintenant)


@router.get("/config")
def config() -> dict:
    """Listes fermées utiles à l'interface (catégories de sport, champs attendus du journal)."""
    return {
        "categories_sport": list(journal_svc.CATEGORIES_SPORT),
        "champs_attendus": compagnon.CHAMPS_ATTENDUS,
        "prenom": profil.prenom(),
        "pages_masquees": profil.pages_masquees(),
    }


@router.get("/aujourdhui")
def aujourdhui(date: str | None = Query(default=None)) -> dict:
    """Tout ce dont la page Aujourd'hui a besoin, en un seul appel : journal, progression
    (champs remplis sur attendus), détail des champs et messages du compagnon.
    """
    jour = _jour(date)
    entree = journal_svc.lire(jour)
    remplis = compagnon.champs_remplis(entree)
    fait, total = compagnon.progression(entree)
    return {
        "date": jour.isoformat(),
        "journal": entree,
        "progression": {"fait": fait, "total": total},
        "champs": [
            {"cle": cle, "libelle": lib, "rempli": remplis[cle]}
            for cle, lib in compagnon.CHAMPS_ATTENDUS.items()
        ],
        "messages": [m.to_dict() for m in _messages(jour)],
    }


@router.put("/journal/{date}")
def enregistrer_journal(date: str, saisie: JournalIn) -> dict:
    """Enregistre le journal d'un jour par **fusion** : les champs absents de la saisie gardent
    leur valeur. Pourquoi : l'interface et le chrono écrivent chacun une partie du journal ;
    un remplacement complet effacerait le travail de l'autre. 422 si une valeur est invalide.
    """
    jour = _jour(date)
    valeurs = saisie.model_dump(exclude={"seances"}, exclude_unset=True)
    seances = [s.model_dump() for s in saisie.seances] if saisie.seances is not None else None
    existant = journal_svc.lire(jour) or {}
    fusion = {**{k: existant.get(k) for k in journal_svc.normaliser({})}, **valeurs}
    try:
        journal_svc.enregistrer(jour, fusion, seances)
    except journal_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    return journal_svc.lire(jour)


@router.get("/compagnon")
def messages_compagnon(date: str | None = Query(default=None)) -> dict:
    """Messages du compagnon pour un jour (aujourd'hui par défaut)."""
    return {"messages": [m.to_dict() for m in _messages(_jour(date))]}


PREFIXE_NOTE = "Dit à Jarvis : "


@router.post("/compagnon/discuter")
def discuter(question: QuestionIn, taches_de_fond: BackgroundTasks) -> dict:
    """Réponse du compagnon et messages à jour. Niveau 2 : Claude répond à partir des notes, du
    journal, des tâches et du coffre Obsidian (src/cerveau/question.py), en citant ses sources,
    et Jarvis fait ce qui est demandé (rendez-vous, tâche, plan refait : src/cerveau/discussion.py) ;
    `actions` : compte rendu de ce qui a été fait. Niveau 1 (Claude coupé ou en échec) : résumé
    des relances, sans IA. Chaque échange est noté dans l'historique du jour (Markdown, Obsidian).
    Les ordres de navigation (« ouvre sport ») sont traités par l'interface, pas ici."""
    maintenant = commun.now_local()
    jour = maintenant.date()
    msgs = _messages(jour)
    resultat: dict = {"niveau": 1, "sources": [], "actions": []}
    if ia.programme() is not None:
        try:
            with db_session() as conn:
                r = question_svc.repondre(
                    conn,
                    question.message,
                    jour,
                    [h.model_dump() for h in question.historique],
                    heure=f"{maintenant:%H:%M}",
                )
                comptes = discussion.executer(
                    conn,
                    r.pop("actions"),
                    jour,
                    maintenant,
                    lambda d: journee_svc.evenements_du_jour(d)[0],
                    question.message,
                )
                # Ce que Tim a raconté va dans sa note du jour ; ce qui vient d'être fait
                # (mesure, tâche, rendez-vous) n'y est pas reproposé (retirer_doublons).
                a_noter = r.pop("a_noter", "")
                if m := apprentissage.proposer(conn, r.pop("a_retenir", None), jour):
                    comptes.append(
                        f"À valider : je retiens « {m['titre']} » ? Quand : {m['quand']} "
                        f"Je ferai : {m['faire']} Réponds oui ou non, ici ou dans « Ce que Jarvis sait »."
                    )
                if a_noter:
                    note_svc.ajouter(
                        conn, jour.isoformat(), f"{PREFIXE_NOTE}{a_noter}", question.source
                    )
                    comptes.append("✓ Ajouté à ta note du jour.")
            if a_noter:  # le reste est trié par Claude après la réponse, sans la retarder
                taches_de_fond.add_task(note_svc.trier, jour.isoformat())
            if comptes:
                r["reponse"] += "\n\n" + "\n".join(comptes)
                msgs = _messages(jour)  # un rendez-vous ou une tâche change les relances
            resultat = {"niveau": 2, **r, "actions": comptes}
        except ia.IAIndisponible as exc:
            # Pas de liste de relances ici : elle n'a rien à voir avec la demande (hors sujet).
            resultat["reponse"] = (
                f"Claude ne répond pas ({exc}). Ta demande n'a pas été faite : réessaie dans un "
                "moment, ou fais-la à la main."
            )
    else:
        resultat["reponse"] = compagnon.repondre(question.message, msgs)
    discussion.noter(maintenant, question.message, resultat["reponse"], resultat["sources"])
    return {**resultat, "messages": [m.to_dict() for m in msgs]}


@router.get("/accueil")
def accueil() -> dict:
    """Données des cartes de l'accueil : tendance de concentration, phrases de sport,
    devoirs triés par date de rendu, to-do NLH (prochaines tâches et compte)."""
    return accueil_svc.cartes(commun.today_local())
