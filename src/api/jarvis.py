"""API de la nouvelle interface Jarvis (Next.js) : journal, compagnon et pages par domaine.

Montée sous /api/v1 par `src/api/main.py`, protégée par le même jeton que le reste de l'API.
L'interface Next.js l'appelle côté serveur : le jeton ne part jamais dans le navigateur.

Conventions communes à toutes les routes (les respecter en ajoutant une route) :

- **Authentification** : `require_token` (jeton Bearer comparé en temps constant) est appliqué au
  routeur entier dans `main.py` ; aucune route ici ne doit le contourner.
- **Erreurs** : saisie invalide → 422 avec un message en français lisible par l'utilisateur
  (jamais une trace technique) ; objet absent → 404 ; action impossible dans l'état courant
  (chrono déjà lancé…) → 409. Une erreur inattendue reste une 500 : on ne la masque pas.
- **Dates** : `AAAA-MM-JJ`, « aujourd'hui » = fuseau de `config/user.toml` (`core.tz`), jamais
  l'horloge UTC du serveur. Les heures stockées sont locales et naïves.
- **Écritures du journal** : toujours par fusion (lire, compléter, réécrire), car plusieurs
  écrans écrivent chacun une partie de la même ligne (journal, chrono, NLH, sport).
- **Argent** : centimes entiers de bout en bout ; un nombre à virgule est refusé.
- **Réponses** : après une écriture, on renvoie l'état complet de la page concernée, pour que
  l'interface se mette à jour sans second appel ni état local à réconcilier.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import time
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.api.dictee_distante import lire_audio
from src.cerveau import discussion, ia
from src.cerveau import question as question_svc
from src.cerveau import service as note_svc
from src.core import logs, profil
from src.core.tz import now_local, today_local
from src.database.connection import db_session
from src.jarvis import compagnon, donnees
from src.services import accueil as accueil_svc
from src.services import agenda as agenda_svc
from src.services import bilan as bilan_svc
from src.services import budget as budget_svc
from src.services import concentration as concentration_svc
from src.services import dictee as dictee_svc
from src.services import ecole as ecole_svc
from src.services import ecran as ecran_svc
from src.services import journal as journal_svc
from src.services import journee as journee_svc
from src.services import minuteur as minuteur_svc
from src.services import objectifs as objectifs_svc
from src.services import pilote as pilote_svc
from src.services import planificateur
from src.services import pochettes as pochettes_svc
from src.services import projets as projets_svc
from src.services import savoirs as savoirs_svc
from src.services import semaine as semaine_svc
from src.services import sport as sport_svc
from src.services import systeme as systeme_svc

router = APIRouter(prefix="/api/v1", tags=["jarvis"])


class SeanceIn(BaseModel):
    """Une séance de sport du journal. `categorie` est validée par le service (liste fermée
    `journal.CATEGORIES_SPORT`), pas ici : une seule source de vérité pour l'API et le terminal.
    """

    categorie: str = Field(max_length=500)
    duree_min: int | None = Field(default=None, ge=0, le=600)
    notes: str | None = Field(default=None, max_length=20_000)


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


class ObjectifIn(BaseModel):
    """Création d'un objectif. Le domaine est vérifié par le service (`objectifs.DOMAINES`)
    pour renvoyer un message en français plutôt qu'une erreur de schéma.
    """

    titre: str = Field(min_length=1, max_length=200)
    domaine: str = Field(max_length=500)
    date_cible: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=2000)

    mesure: str | None = Field(
        default=None, max_length=500
    )  # objectif mesuré automatiquement (voir services.mesures)
    cible: float | None = None


class ObjectifMaj(BaseModel):
    """Modification partielle : seuls les champs envoyés sont pris en compte (`exclude_unset`)."""

    titre: str | None = Field(default=None, min_length=1, max_length=200)
    domaine: str | None = Field(default=None, max_length=500)
    date_cible: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=2000)
    statut: str | None = Field(default=None, max_length=500)

    mesure: str | None = Field(
        default=None, max_length=500
    )  # objectif mesuré automatiquement (voir services.mesures)
    cible: float | None = None


class TacheIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    date_echeance: str | None = Field(default=None, max_length=500)


class TacheMaj(BaseModel):
    """Coche ou décoche (sert aussi à annuler une suppression : restaure la tâche annulée),
    et/ou change l'échéance (« Reporter » ; null l'enlève). Seuls les champs envoyés comptent."""

    fait: bool | None = None
    date_echeance: str | None = Field(default=None, max_length=500)


class DemarrageIn(BaseModel):
    """Démarrage du chrono : domaine et objectif liés sont facultatifs."""

    domaine: str | None = Field(default=None, max_length=500)
    objectif_id: int | None = None


class MinuteurIn(BaseModel):
    """Réglages d'une séance Pomodoro. Les bornes 1–180 min sont vérifiées explicitement
    (message clair) plutôt que par `Field`, dont l'erreur serait une liste technique.
    """

    travail_min: int = 25
    pause_min: int = 5
    pause_longue: bool = False
    domaine: str | None = Field(default=None, max_length=500)
    objectif_id: int | None = None


class SeanceAjout(SeanceIn):
    """Ajout rapide d'une séance ; `date` absente = aujourd'hui (fuseau configuré)."""

    date: str | None = Field(default=None, max_length=500)


class NlhJour(BaseModel):
    """Avancée NLH du jour : texte libre et pourcentage global 0–100, écrits dans le journal."""

    nlh_avancement: str | None = Field(default=None, max_length=2000)
    nlh_pct: int | None = Field(default=None, ge=0, le=100)


class ProjetIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    objectif_id: int | None = None


class StatutProjet(BaseModel):
    statut: str = Field(max_length=500)


class Libelle(BaseModel):
    titre: str = Field(min_length=1, max_length=200)


class LienIn(BaseModel):
    """Lien rapide d'un projet. L'URL doit commencer par https:// (vérifié par le service :
    pas de javascript:, pas de http en clair, pas d'espace).
    """

    titre: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=1, max_length=2000)


class LienMaj(BaseModel):
    titre: str | None = Field(default=None, max_length=200)
    url: str | None = Field(default=None, max_length=2000)


class NoteIn(BaseModel):
    texte: str = Field(min_length=1, max_length=4000)
    date: str | None = Field(default=None, max_length=500)


class ProgrammeIn(BaseModel):
    nom: str = Field(min_length=1, max_length=200)
    organisme: str | None = Field(default=None, max_length=200)
    pays: str | None = Field(default=None, max_length=100)
    url: str | None = Field(default=None, max_length=2000)
    statut: str | None = Field(default=None, max_length=500)
    ouverture: str | None = Field(default=None, max_length=500)
    date_limite: str | None = Field(default=None, max_length=500)
    financement: str | None = Field(default=None, max_length=500)
    langue: str | None = Field(default=None, max_length=100)
    conditions: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)


class EtapeIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    programme_id: int | None = None
    echeance: str | None = Field(default=None, max_length=500)


class LienPiloteIn(BaseModel):
    titre: str = Field(min_length=1, max_length=200)
    url: str | None = Field(default=None, max_length=2000)
    categorie: str = Field(default="Autre", max_length=500)
    notes: str | None = Field(default=None, max_length=2000)


class CoursIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    intitule: str = Field(min_length=1, max_length=200)
    semestre: str = Field(min_length=1, max_length=40)


class CoursMaj(BaseModel):
    en_cours: bool | None = None
    note: str | None = Field(default=None, max_length=20)


class TravailIn(BaseModel):
    genre: str = Field(max_length=500)
    titre: str = Field(min_length=1, max_length=200)
    date_echeance: str = Field(max_length=500)
    cours_id: int | None = None


class TravailMaj(BaseModel):
    fait: bool | None = None
    note_obtenue: str | None = Field(default=None, max_length=20)


class DepenseIn(BaseModel):
    """Dépense en **centimes entiers**. Un nombre à virgule est refusé (422) : jamais de float
    pour de l'argent, la conversion « 12,50 » → 1250 est faite côté interface.
    """

    date: str | None = Field(default=None, max_length=500)
    montant_centimes: int
    categorie_id: int
    libelle: str | None = Field(default=None, max_length=200)


class CategorieIn(BaseModel):
    nom: str = Field(min_length=1, max_length=60)
    plafond_centimes: int = 0


class CategorieMaj(BaseModel):
    plafond_centimes: int | None = None
    actif: bool | None = None


class MoisIn(BaseModel):
    """Revenus et objectif d'épargne d'un mois, en centimes entiers (0 autorisé)."""

    revenus_centimes: int = 0
    objectif_epargne_centimes: int = 0


class AjoutConcentration(BaseModel):
    """Temps de concentration fait sans le chrono ; bornes vérifiées par le service."""

    minutes: int
    domaine: str | None = Field(default=None, max_length=500)
    date: str | None = Field(default=None, max_length=500)  # AAAA-MM-JJ ; aujourd'hui par défaut
    # Heure de début réelle (séance hors ligne) : fixe le jour, et un renvoi
    # de la même séance est ignoré.
    debut: dt.datetime | None = None


class EchangeIn(BaseModel):
    de: Literal["moi", "jarvis"]
    texte: str = Field(max_length=4000)


class QuestionIn(BaseModel):
    """Question libre au compagnon ; 2000 caractères au plus. `historique` : derniers échanges de
    la discussion (6 au plus servent), pour les questions de suite (« et la semaine d'avant ? »)."""

    message: str = Field(min_length=1, max_length=2000)
    historique: list[EchangeIn] = Field(default_factory=list, max_length=20)
    source: Literal["pc", "telephone", "tablette"] = "pc"  # appareil, pour la note du jour


def _jour(valeur: str | None) -> dt.date:
    """Date demandée (`AAAA-MM-JJ`) ou aujourd'hui dans le fuseau configuré.

    Toute date illisible donne 422 avec un message lisible, jamais une 500.
    """
    if not valeur:
        return today_local()
    try:
        return dt.date.fromisoformat(valeur)
    except ValueError as exc:
        raise HTTPException(422, f"Date invalide : {valeur!r} (format AAAA-MM-JJ)") from exc


def _messages(jour: dt.date) -> list[compagnon.Message]:
    """Messages du compagnon pour `jour`.

    Pour un autre jour que aujourd'hui, on se place à midi : les règles « du soir »
    (bilan non rempli) ne doivent pas se déclencher en consultant le passé.
    """
    maintenant = now_local()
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
    maintenant = now_local()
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
                )
                # Ce que Tim a raconté va dans sa note du jour ; ce qui vient d'être fait
                # (mesure, tâche, rendez-vous) n'y est pas reproposé (retirer_doublons).
                a_noter = r.pop("a_noter", "")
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


# ─── Objectifs et tâches ─────────────────────────────────────────────


def _ou_422(fn, *args):
    """Exécute `fn` et traduit les erreurs de saisie métier en 422 (message en français)."""
    try:
        return fn(*args)
    except (objectifs_svc.ObjectifInvalide, concentration_svc.ConcentrationImpossible) as exc:
        raise HTTPException(422, str(exc)) from exc


def _ou_404(valeur, quoi: str):
    """Renvoie `valeur`, ou 404 si le service a répondu `None` (« introuvable »)."""
    if valeur is None:
        raise HTTPException(404, f"{quoi} introuvable")
    return valeur


@router.get("/objectifs")
def objectifs() -> dict:
    """Objectifs non abandonnés, avec avancement et état (ok / retard / depasse) calculés par
    les mêmes règles que le compagnon, et la liste des domaines."""
    return {
        "domaines": {k: lib for k, (lib, _) in objectifs_svc.DOMAINES.items()},
        "objectifs": objectifs_svc.liste_jarvis(today_local()),
    }


@router.post("/objectifs", status_code=201)
def creer_objectif(saisie: ObjectifIn) -> dict:
    """Crée un objectif et le renvoie tel que listé (avec avancement). 422 si invalide."""
    oid = _ou_422(
        objectifs_svc.creer_jarvis,
        saisie.titre,
        saisie.domaine,
        saisie.date_cible,
        saisie.description,
        saisie.mesure,
        saisie.cible,
    )
    return next(o for o in objectifs_svc.liste_jarvis(today_local()) if o["id"] == oid)


@router.patch("/objectifs/{objectif_id}")
def modifier_objectif(objectif_id: int, saisie: ObjectifMaj) -> dict:
    """Modifie un objectif. Un objectif passé à « abandonne » n'est plus listé : on renvoie
    alors un résumé minimal plutôt qu'une 404 trompeuse. 404 si l'id n'existe pas.
    """
    champs = saisie.model_dump(exclude_unset=True)
    _ou_404(_ou_422(objectifs_svc.modifier_jarvis, objectif_id, champs), "Objectif")
    return next(
        (o for o in objectifs_svc.liste_jarvis(today_local()) if o["id"] == objectif_id),
        {"id": objectif_id, "statut": "abandonne"},
    )


@router.get("/objectifs/{objectif_id}/taches")
def taches(objectif_id: int) -> dict:
    """Tâches non annulées d'un objectif. 404 si l'objectif n'existe pas."""
    return {"taches": _ou_404(objectifs_svc.taches_jarvis(objectif_id), "Objectif")}


@router.post("/objectifs/{objectif_id}/taches", status_code=201)
def creer_tache(objectif_id: int, saisie: TacheIn) -> dict:
    """Ajoute une tâche (échéance facultative) ; elle alimente les « tâches du jour »."""
    return _ou_404(
        _ou_422(objectifs_svc.creer_tache_jarvis, objectif_id, saisie.titre, saisie.date_echeance),
        "Objectif",
    )


@router.get("/taches")
def taches_libres() -> dict:
    """Tâches rattachées à aucun objectif : celles de la note du jour, devoirs et examens."""
    return {"taches": objectifs_svc.taches_libres()}


@router.post("/taches", status_code=201)
def creer_tache_libre(saisie: TacheIn) -> dict:
    """Ajoute une tâche hors objectif (échéance facultative). 422 si invalide."""
    return _ou_422(objectifs_svc.creer_tache_libre, saisie.titre, saisie.date_echeance)


@router.patch("/taches/{tache_id}")
def maj_tache(tache_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche une tâche (ou la restaure si elle avait été supprimée), change son échéance."""
    modifs = saisie.model_dump(exclude_unset=True)
    return _ou_404(
        _ou_422(
            objectifs_svc.maj_tache_jarvis,
            tache_id,
            modifs.get("fait"),
            modifs.get("date_echeance"),
            "date_echeance" in modifs,
        ),
        "Tâche",
    )


@router.delete("/taches/{tache_id}")
def supprimer_tache(tache_id: int) -> dict:
    """Renvoie la tâche telle qu'avant la suppression : PATCH {fait} la restaure."""
    return _ou_404(objectifs_svc.supprimer_tache_jarvis(tache_id), "Tâche")


# ─── Concentration ───────────────────────────────────────────────────


def _etat_concentration(jour: dt.date) -> dict:
    """Session active (avec le temps écoulé calculé côté serveur), sessions et total du jour."""
    sessions = concentration_svc.du_jour(jour)
    return {
        "date": jour.isoformat(),
        "active": concentration_svc.active(now_local()),
        "sessions": sessions,
        "total_min": round(sum(s["duree_min"] or 0 for s in sessions), 1),
    }


@router.get("/concentration")
def concentration(date: str | None = Query(default=None)) -> dict:
    """État du chrono pour un jour : la source de vérité est le serveur, ce qui permet au
    chrono de survivre à un rechargement de page.
    """
    return _etat_concentration(_jour(date))


@router.post("/concentration/demarrer", status_code=201)
def demarrer_concentration(saisie: DemarrageIn) -> dict:
    """Démarre une session. 409 si une session (chrono ou minuteur) tourne déjà, 422 si le
    domaine est inconnu.
    """
    if saisie.domaine is not None and saisie.domaine not in objectifs_svc.DOMAINES:
        raise HTTPException(422, f"Domaine inconnu : {saisie.domaine!r}.")
    try:
        concentration_svc.demarrer(now_local(), saisie.domaine, saisie.objectif_id)
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    return _etat_concentration(today_local())


@router.post("/concentration/arreter")
def arreter_concentration() -> dict:
    """Arrête la session en cours : durée à la seconde, ajoutée au `focus_min` du journal du
    jour de la session (fusion, plafonnée à 24 h). 409 s'il n'y a rien à arrêter.
    """
    try:
        session = concentration_svc.arreter(now_local())
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    etat = _etat_concentration(dt.date.fromisoformat(session["date"]))
    return {
        **etat,
        "arretee": session,
        "journal_focus_min": (journal_svc.lire(session["date"]) or {}).get("focus_min"),
    }


# ─── Minuteur Pomodoro ───────────────────────────────────────────────


def _minuteur(action, *args) -> dict:
    """Exécute une action du minuteur à l'heure du serveur ; renvoie minuteur + chrono.
    409 si l'action n'a pas de sens dans l'état courant (ex. reprendre sans pause).
    """
    try:
        etat = action(now_local(), *args)
    except minuteur_svc.MinuteurImpossible as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"minuteur": etat, "concentration": _etat_concentration(today_local())}


@router.get("/minuteur")
def minuteur() -> dict:
    """État du minuteur. La lecture fait aussi avancer les phases échues (travail → pause →
    prêt) : un onglet qui dormait retrouve un état juste, séances closes à l'heure exacte.
    """
    return _minuteur(minuteur_svc.etat)


@router.post("/minuteur/demarrer")
def demarrer_minuteur(saisie: MinuteurIn) -> dict:
    """Lance une séance de travail Pomodoro. 422 si les durées sortent de 1–180 min ou si le
    domaine est inconnu, 409 si le minuteur ou le chrono tourne déjà.
    """
    if saisie.domaine is not None and saisie.domaine not in objectifs_svc.DOMAINES:
        raise HTTPException(422, f"Domaine inconnu : {saisie.domaine!r}.")
    for nom, valeur in (("Travail", saisie.travail_min), ("Pause", saisie.pause_min)):
        if not minuteur_svc.BORNES_MIN[0] <= valeur <= minuteur_svc.BORNES_MIN[1]:
            raise HTTPException(422, f"{nom} : entre 1 et 180 minutes.")
    return _minuteur(
        minuteur_svc.demarrer,
        saisie.travail_min,
        saisie.pause_min,
        saisie.pause_longue,
        saisie.domaine,
        saisie.objectif_id,
    )


@router.post("/minuteur/{action}")
def action_minuteur(action: str) -> dict:
    """Pause, reprendre, passer la pause ou arrêter. Liste fermée : 404 pour toute autre action."""
    actions = {
        "pause": minuteur_svc.suspendre,
        "reprendre": minuteur_svc.reprendre,
        "passer": minuteur_svc.passer_pause,
        "arreter": minuteur_svc.arreter,
    }
    if action not in actions:
        raise HTTPException(404, "Action inconnue")
    return _minuteur(actions[action])


class EcranOuvrirIn(BaseModel):
    page: str = Field(max_length=500)


@router.post("/ecran/ouvrir")
def ecran_ouvrir(saisie: EcranOuvrirIn) -> dict:
    """Ouvre une page de Jarvis sur l'écran principal du PC (raccourcis de la bande du ScreenPad).
    422 si la page n'est pas dans la liste fermée.
    """
    try:
        ecran_svc.ouvrir(saisie.page)
    except ValueError as exc:
        raise HTTPException(422, "Page non autorisée.") from exc
    return {"ouvert": saisie.page}


# ─── Méthode de la semaine ───────────────────────────────────────────


class SemaineIn(BaseModel):
    mode: str | None = Field(default=None, max_length=500)
    priorites: list[str | None] | None = None
    faits: list[bool] | None = None


class PilotestIn(BaseModel):
    date: str = Field(max_length=500)
    duree_min: int | None = None
    score: float | None = None
    notes: str | None = Field(default=None, max_length=20_000)


def _semaine(action, *args):
    """Traduit les erreurs de saisie de la méthode en 422."""
    try:
        return action(*args)
    except semaine_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/semaine")
def semaine() -> dict:
    """Semaine en cours : mode, 3 priorités, compteurs face aux cibles, revue du dimanche."""
    return semaine_svc.etat(today_local())


@router.put("/semaine/{lundi}")
def modifier_semaine(lundi: str, saisie: SemaineIn) -> dict:
    """Mode, priorités ou cases d'une semaine (désignée par son lundi). 422 si invalide."""
    _semaine(semaine_svc.modifier, lundi, saisie.mode, saisie.priorites, saisie.faits)
    return semaine_svc.etat(today_local())


@router.post("/semaine/{lundi}/revue")
def terminer_revue(lundi: str) -> dict:
    """Revue du dimanche faite pour la semaine qui commence `lundi`."""
    _semaine(semaine_svc.terminer_revue, lundi, now_local())
    return semaine_svc.etat(today_local())


@router.get("/pilotest")
def pilotest() -> dict:
    """Sessions Pilotest (récentes d'abord) et série des scores."""
    return semaine_svc.pilotest()


@router.post("/pilotest", status_code=201)
def ajouter_pilotest(saisie: PilotestIn) -> dict:
    """Ajoute une session. 422 si la date, la durée ou le score (0-100) sont invalides."""
    _semaine(
        semaine_svc.ajouter_pilotest, saisie.date, saisie.duree_min, saisie.score, saisie.notes
    )
    return semaine_svc.pilotest()


@router.delete("/pilotest/{session_id}")
def supprimer_pilotest(session_id: int) -> dict:
    if not semaine_svc.supprimer_pilotest(session_id):
        raise HTTPException(404, "Session introuvable")
    return semaine_svc.pilotest()


# ─── Sport ───────────────────────────────────────────────────────────


@router.get("/sport")
def sport(date: str | None = Query(default=None)) -> dict:
    """Séances sur 7 et 30 jours (kiné à part), courbe poids/sommeil sur 14 jours."""
    return sport_svc.tableau(_jour(date))


@router.post("/sport/seances", status_code=201)
def ajouter_seance(saisie: SeanceAjout) -> dict:
    """Ajoute une séance au jour donné sans remplacer les autres. 422 si la catégorie est
    inconnue ou si la séance est vide.
    """
    jour = _jour(saisie.date)
    try:
        sport_svc.ajouter_seance(jour, saisie.model_dump(exclude={"date"}))
    except journal_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    return sport_svc.tableau(today_local())


@router.delete("/sport/seances/{seance_id}")
def supprimer_seance(seance_id: int) -> dict:
    """Supprime une séance (définitivement : c'est une saisie, pas un historique). 404 sinon."""
    if not sport_svc.supprimer_seance(seance_id):
        raise HTTPException(404, "Séance introuvable")
    return sport_svc.tableau(today_local())


class SommeilIn(BaseModel):
    """Durée d'une nuit passée, rangée sur le jour du réveil ; `null` l'efface."""

    sommeil_min: int | None = None


class PoidsIn(BaseModel):
    """Pesée d'un jour ; `null` l'efface."""

    poids_kg: float | None = None


@router.put("/sport/sommeil/{date}")
def saisir_sommeil(date: str, saisie: SommeilIn) -> dict:
    """Sommeil saisi après coup (ex. les nuits du week-end, le mardi). 422 si peu plausible."""
    jour = _jour(date)
    if jour > today_local():
        raise HTTPException(422, "Impossible de noter le sommeil d'une nuit à venir.")
    try:
        journal_svc.saisir_sommeil(jour, saisie.sommeil_min)
    except journal_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    return sport_svc.tableau(today_local())


@router.put("/sport/poids/{date}")
def saisir_poids(date: str, saisie: PoidsIn) -> dict:
    """Pesée d'un jour quelconque, passé compris (ex. historique 2025). 422 si peu plausible."""
    jour = _jour(date)
    if jour > today_local():
        raise HTTPException(422, "Impossible de noter une pesée à venir.")
    try:
        journal_svc.saisir_poids(jour, saisie.poids_kg)
    except journal_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc
    return sport_svc.tableau(today_local())


# ─── Projet perso ────────────────────────────────────────────────────


def _projet(action, *args):
    """Traduit les erreurs de saisie des projets en 422."""
    try:
        return action(*args)
    except projets_svc.ProjetInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/projets")
def projets() -> dict:
    """NLH (journal, liens, notes, to-do) puis les autres projets en cours ou en pause."""
    return projets_svc.tableau(today_local())


@router.put("/projets/nlh/jour")
def noter_nlh(saisie: NlhJour) -> dict:
    """Avancée du jour et pourcentage NLH, écrits dans le journal (fusion). Un texte vide
    est enregistré comme absent, pas comme chaîne vide.
    """
    texte = (saisie.nlh_avancement or "").strip() or None
    _projet(projets_svc.noter_nlh, today_local(), texte, saisie.nlh_pct)
    return projets_svc.tableau(today_local())


@router.post("/projets", status_code=201)
def creer_projet(saisie: ProjetIn) -> dict:
    """Crée un projet, éventuellement lié à un objectif existant (422 sinon)."""
    _projet(projets_svc.creer_projet_jarvis, saisie.titre, saisie.description, saisie.objectif_id)
    return projets_svc.tableau(today_local())


@router.patch("/projets/{projet_id}")
def statut_projet(projet_id: int, saisie: StatutProjet) -> dict:
    """Change le statut d'un projet. Terminé ou abandonné : il disparaît de la page."""
    _projet(projets_svc._cle, str(projet_id))
    try:
        projets_svc.changer_statut(projet_id, saisie.statut)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return projets_svc.tableau(today_local())


@router.post("/projets/{projet_id}/phases", status_code=201)
def ajouter_phase(projet_id: int, saisie: Libelle) -> dict:
    """Ajoute une phase en dernière position. 422 si le projet n'existe pas."""
    _projet(projets_svc.ajouter_phase_jarvis, projet_id, saisie.titre)
    return projets_svc.tableau(today_local())


@router.post("/projet-phases/{phase_id}/taches", status_code=201)
def ajouter_tache_projet(phase_id: int, saisie: Libelle) -> dict:
    """Ajoute une tâche à une phase. 422 si la phase n'existe pas."""
    _projet(projets_svc.ajouter_tache_jarvis, phase_id, saisie.titre)
    return projets_svc.tableau(today_local())


@router.patch("/projet-taches/{tache_id}")
def cocher_tache_projet(tache_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche une tâche de projet. 404 si elle n'existe pas."""
    if not projets_svc.cocher_tache_jarvis(tache_id, saisie.fait):
        raise HTTPException(404, "Tâche introuvable")
    return projets_svc.tableau(today_local())


@router.post("/projets/{projet}/liens", status_code=201)
def ajouter_lien_projet(projet: str, saisie: LienIn) -> dict:
    """Ajoute un lien rapide (`projet` = « nlh » ou id). URL https:// obligatoire."""
    _projet(projets_svc.ajouter_lien_jarvis, projet, saisie.titre, saisie.url)
    return projets_svc.tableau(today_local())


@router.patch("/projet-liens/{lien_id}")
def modifier_lien_projet(lien_id: int, saisie: LienMaj) -> dict:
    """Renomme un lien ou corrige son adresse ; les champs absents sont gardés."""
    if not _projet(projets_svc.modifier_lien_jarvis, lien_id, saisie.titre, saisie.url):
        raise HTTPException(404, "Lien introuvable")
    return projets_svc.tableau(today_local())


@router.delete("/projet-liens/{lien_id}")
def supprimer_lien_projet(lien_id: int) -> dict:
    """Supprime un lien rapide. 404 si l'id n'existe pas."""
    if not projets_svc.supprimer_lien_jarvis(lien_id):
        raise HTTPException(404, "Lien introuvable")
    return projets_svc.tableau(today_local())


@router.post("/projets/{projet}/notes", status_code=201)
def ajouter_note_projet(projet: str, saisie: NoteIn) -> dict:
    """Ajoute une note datée (aujourd'hui par défaut) à NLH ou à un projet."""
    jour = _jour(saisie.date)
    _projet(projets_svc.ajouter_note_jarvis, projet, jour.isoformat(), saisie.texte)
    return projets_svc.tableau(today_local())


@router.delete("/projet-notes/{note_id}")
def supprimer_note_projet(note_id: int) -> dict:
    """Supprime une note datée. 404 si l'id n'existe pas."""
    if not projets_svc.supprimer_note_jarvis(note_id):
        raise HTTPException(404, "Note introuvable")
    return projets_svc.tableau(today_local())


# ─── Pilote ──────────────────────────────────────────────────────────


def _pilote(action, *args):
    """Traduit les erreurs de saisie du projet pilote en 422."""
    try:
        return action(*args)
    except pilote_svc.SaisieInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/pilote")
def pilote() -> dict:
    """Programmes (avec étapes, jours restants, badge « date limite proche »), parcours, liens."""
    return pilote_svc.tableau(today_local())


@router.post("/pilote/programmes", status_code=201)
def creer_programme(saisie: ProgrammeIn) -> dict:
    """Ajoute un programme cadets. La date limite ne peut pas précéder l'ouverture (422)."""
    _pilote(pilote_svc.creer_programme, saisie.model_dump(exclude_none=True))
    return pilote_svc.tableau(today_local())


@router.patch("/pilote/programmes/{programme_id}")
def statut_programme(programme_id: int, saisie: StatutProjet) -> dict:
    """Change seulement le statut d'un programme (les autres champs sont gardés)."""
    if not _pilote(pilote_svc.changer_statut, programme_id, saisie.statut):
        raise HTTPException(404, "Programme introuvable")
    return pilote_svc.tableau(today_local())


@router.post("/pilote/etapes", status_code=201)
def ajouter_etape_pilote(saisie: EtapeIn) -> dict:
    """Ajoute une étape à un programme, ou au parcours général si `programme_id` est absent."""
    if saisie.programme_id is not None and not pilote_svc.programme_existe(saisie.programme_id):
        raise HTTPException(404, "Programme introuvable")
    _pilote(pilote_svc.ajouter_etape, saisie.programme_id, saisie.titre, saisie.echeance)
    return pilote_svc.tableau(today_local())


@router.patch("/pilote/etapes/{etape_id}")
def cocher_etape_pilote(etape_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche une étape. 404 si elle n'existe pas."""
    if not pilote_svc.etape_existe(etape_id):
        raise HTTPException(404, "Étape introuvable")
    pilote_svc.cocher_etape(etape_id, saisie.fait)
    return pilote_svc.tableau(today_local())


@router.delete("/pilote/etapes/{etape_id}")
def supprimer_etape_pilote(etape_id: int) -> dict:
    """Supprime une étape. 404 si elle n'existe pas."""
    if not pilote_svc.etape_existe(etape_id):
        raise HTTPException(404, "Étape introuvable")
    pilote_svc.supprimer_etape(etape_id)
    return pilote_svc.tableau(today_local())


@router.post("/pilote/liens", status_code=201)
def ajouter_lien_pilote(saisie: LienPiloteIn) -> dict:
    """Ajoute un lien utile (catégorie dans une liste fermée, sinon 422)."""
    _pilote(pilote_svc.ajouter_lien, saisie.titre, saisie.url, saisie.categorie, saisie.notes)
    return pilote_svc.tableau(today_local())


@router.delete("/pilote/liens/{lien_id}")
def supprimer_lien_pilote(lien_id: int) -> dict:
    """Supprime un lien utile. 404 si l'id n'existe pas."""
    if not pilote_svc.lien_existe(lien_id):
        raise HTTPException(404, "Lien introuvable")
    pilote_svc.supprimer_lien(lien_id)
    return pilote_svc.tableau(today_local())


# ─── École ───────────────────────────────────────────────────────────


def _ecole(action, *args):
    """Traduit les erreurs de saisie de l'école en 422."""
    try:
        return action(*args)
    except ecole_svc.EcoleInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/ecole")
def ecole() -> dict:
    """Cours, devoirs, examens (avec jours restants) et notions apprises du journal."""
    return ecole_svc.tableau(today_local())


@router.post("/ecole/cours", status_code=201)
def ajouter_cours(saisie: CoursIn) -> dict:
    """Ajoute un cours au semestre. 422 si le couple (semestre, code) existe déjà."""
    _ecole(ecole_svc.ajouter_cours, saisie.code, saisie.intitule, saisie.semestre)
    return ecole_svc.tableau(today_local())


@router.patch("/ecole/cours/{cours_id}")
def modifier_cours(cours_id: int, saisie: CoursMaj) -> dict:
    """Marque un cours « en cours » ou non, et/ou enregistre sa note."""
    if not ecole_svc.modifier_cours(cours_id, saisie.en_cours, saisie.note):
        raise HTTPException(404, "Cours introuvable")
    return ecole_svc.tableau(today_local())


@router.post("/ecole/travaux", status_code=201)
def ajouter_travail(saisie: TravailIn) -> dict:
    """Ajoute un devoir ou un examen. C'est une tâche avec échéance : le compagnon le
    rappelle donc dans les « tâches du jour » sans code supplémentaire.
    """
    _ecole(
        ecole_svc.ajouter_travail, saisie.genre, saisie.titre, saisie.date_echeance, saisie.cours_id
    )
    return ecole_svc.tableau(today_local())


@router.patch("/ecole/travaux/{travail_id}")
def maj_travail(travail_id: int, saisie: TravailMaj) -> dict:
    """Coche un devoir / un examen passé et/ou enregistre la note. 404 pour une tâche ordinaire."""
    if not _ecole(ecole_svc.maj_travail, travail_id, saisie.fait, saisie.note_obtenue):
        raise HTTPException(404, "Devoir ou examen introuvable")
    return ecole_svc.tableau(today_local())


@router.delete("/ecole/travaux/{travail_id}")
def supprimer_travail(travail_id: int) -> dict:
    """Annule un devoir ou un examen (il reste en base mais n'est plus listé)."""
    if not ecole_svc.supprimer_travail(travail_id):
        raise HTTPException(404, "Devoir ou examen introuvable")
    return ecole_svc.tableau(today_local())


# ─── Savoirs (fichiers de cours, lecture seule) ──────────────────────


def _savoirs(action, *args):
    """Traduit les erreurs de saisie des savoirs en 422."""
    try:
        return action(*args)
    except savoirs_svc.SavoirsInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


# ─── Échanges : pochettes de révision ────────────────────────────────


@router.get("/echanges")
def echanges() -> dict:
    """Pochettes rassemblées par Jarvis (src/services/pochettes.py), la plus récente d'abord."""
    return pochettes_svc.liste()


@router.delete("/echanges/pochettes/{pochette_id}")
def supprimer_pochette(pochette_id: int) -> dict:
    """Supprime une pochette : seulement la liste de liens, jamais les fichiers."""
    return {"supprimee": _ou_404(pochettes_svc.supprimer(pochette_id) or None, "Pochette")}


@router.get("/savoirs")
def savoirs(
    racine: int | None = Query(default=None, ge=0),
    dossier: str = Query(default="", max_length=1000),
) -> dict:
    """État de l'index et contenu d'un dossier (sans `racine` : la liste des dossiers réglés)."""
    return _savoirs(savoirs_svc.tableau, racine, dossier)


@router.get("/savoirs/recherche")
def savoirs_recherche(q: str = Query(default="", max_length=200)) -> dict:
    """Recherche dans le nom, le chemin et le texte des fichiers (tous les mots requis)."""
    return {"q": q, "resultats": savoirs_svc.rechercher(q)}


@router.get("/savoirs/galaxie")
def savoirs_galaxie() -> dict:
    """Périodes, matières, notions et fichiers récents, et leurs liens (vue Galaxie de Cours)."""
    return savoirs_svc.galaxie()


@router.post("/savoirs/actualiser", status_code=202)
def savoirs_actualiser() -> dict:
    """Lance la réindexation en tâche de fond ; l'interface suit `etat.en_cours`."""
    savoirs_svc.actualiser()
    return savoirs_svc.etat()


@router.get("/savoirs/fichiers/{fichier_id}")
def savoirs_fichier(fichier_id: int) -> dict:
    """Un fichier, son aperçu texte et ses fichiers reliés."""
    f = savoirs_svc.fiche(fichier_id)
    if f is None:
        raise HTTPException(404, "Fichier introuvable")
    return f


@router.get("/savoirs/fichiers/{fichier_id}/contenu")
def savoirs_contenu(fichier_id: int, telecharger: bool = False) -> FileResponse:
    """Le fichier lui-même, en flux. Ouvert dans le navigateur seulement pour les PDF, images et
    textes (en text/plain) ; tout le reste part en téléchargement, pour qu'un HTML ou un SVG de
    cours ne s'exécute jamais dans Jarvis."""
    trouve = savoirs_svc.contenu(fichier_id, telecharger)
    if trouve is None:
        raise HTTPException(404, "Fichier introuvable (disque débranché ou fichier déplacé ?)")
    chemin, type_, nom, disposition = trouve
    entetes = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=300"}
    if type_ != "application/pdf":  # le lecteur PDF du navigateur ne marche pas sous « sandbox »
        entetes["Content-Security-Policy"] = "sandbox"
    return FileResponse(
        chemin,
        media_type=type_,
        filename=nom,
        content_disposition_type=disposition,
        headers=entetes,
    )


# ─── Finances et budget (centimes entiers) ───────────────────────────


def _budget(action, *args):
    """Traduit les erreurs de saisie du budget en 422."""
    try:
        return action(*args)
    except budget_svc.BudgetInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


def _tableau_budget(mois: str | None = None) -> dict:
    """Tableau du mois demandé (mois courant par défaut)."""
    jour = today_local()
    return _budget(budget_svc.tableau, mois or jour.isoformat()[:7], jour)


@router.get("/finances")
def finances(mois: str | None = Query(default=None)) -> dict:
    """Budget d'un mois (AAAA-MM) : catégories avec reste, dépenses, revenus, épargne."""
    return _tableau_budget(mois)


@router.post("/finances/depenses", status_code=201)
def ajouter_depense(saisie: DepenseIn) -> dict:
    """Ajoute une dépense et renvoie le tableau **du mois de la dépense** (pas forcément le mois
    affiché), pour que l'interface montre la dépense qu'on vient de saisir.
    """
    jour = _jour(saisie.date)
    _budget(
        budget_svc.ajouter_depense,
        jour.isoformat(),
        saisie.montant_centimes,
        saisie.categorie_id,
        saisie.libelle,
    )
    return _tableau_budget(jour.isoformat()[:7])


@router.delete("/finances/depenses/{depense_id}")
def supprimer_depense(depense_id: int, mois: str | None = Query(default=None)) -> dict:
    """Supprime une dépense ; `mois` choisit le tableau renvoyé."""
    if not budget_svc.supprimer_depense(depense_id):
        raise HTTPException(404, "Dépense introuvable")
    return _tableau_budget(mois)


@router.post("/finances/categories", status_code=201)
def ajouter_categorie(saisie: CategorieIn, mois: str | None = Query(default=None)) -> dict:
    """Ajoute une catégorie, ou réactive une catégorie masquée du même nom."""
    _budget(budget_svc.ajouter_categorie, saisie.nom, saisie.plafond_centimes)
    return _tableau_budget(mois)


@router.patch("/finances/categories/{categorie_id}")
def modifier_categorie(
    categorie_id: int, saisie: CategorieMaj, mois: str | None = Query(default=None)
) -> dict:
    """Change le plafond mensuel (centimes) ou masque / réaffiche une catégorie."""
    if not _budget(
        budget_svc.modifier_categorie, categorie_id, saisie.plafond_centimes, saisie.actif
    ):
        raise HTTPException(404, "Catégorie introuvable")
    return _tableau_budget(mois)


@router.put("/finances/mois/{mois}")
def regler_mois(mois: str, saisie: MoisIn) -> dict:
    """Enregistre les revenus et l'objectif d'épargne d'un mois (création ou mise à jour)."""
    _budget(budget_svc.regler_mois, mois, saisie.revenus_centimes, saisie.objectif_epargne_centimes)
    return _tableau_budget(mois)


# ─── Bilan ───────────────────────────────────────────────────────────


@router.get("/bilan")
def bilan(periode: str = Query(default="semaine")) -> dict:
    """Bilan sur 7 (« semaine ») ou 30 (« mois ») jours glissants, comparé à la période
    précédente de même durée. 422 pour toute autre période.
    """
    try:
        return bilan_svc.bilan(periode, today_local())
    except bilan_svc.BilanInvalide as exc:
        raise HTTPException(422, str(exc)) from exc


# ─── Système ─────────────────────────────────────────────────────────


@router.get("/systeme")
def systeme() -> dict:
    """État de la base, compteurs, sauvegardes et synchronisations (lecture seule)."""
    return systeme_svc.etat()


@router.get("/systeme/machine")
def systeme_machine() -> dict:
    """Ce qui tourne sur le PC : services, ports ouverts, programmes (lecture seule)."""
    return systeme_svc.machine()


@router.post("/systeme/sauvegarde", status_code=201)
def sauvegarder() -> dict:
    """Sauvegarde vérifiée de la base, tout de suite. 500 si la copie est corrompue (rien
    n'est alors remplacé : la rotation n'a lieu qu'après une vérification réussie)."""
    nouvelle = systeme_svc.sauvegarder()
    return {**systeme_svc.etat(), "nouvelle": nouvelle}


# ─── Accueil (cartes) et compléments ─────────────────────────────────


@router.get("/agenda/evenements")
def evenements_agenda(debut: str | None = None, fin: str | None = None) -> dict:
    """Rendez-vous de l'agenda (Radicale) du jour `debut` au jour `fin` inclus (aujourd'hui par
    défaut), 62 jours au plus. Agenda non activé : `actif` faux, liste vide. Serveur injoignable :
    `erreur` renseignée, liste vide (la page s'affiche quand même)."""
    a = _jour(debut)
    b = _jour(fin) if fin else a
    if b < a or (b - a).days > 62:
        raise HTTPException(422, "Période invalide : de 1 à 62 jours, fin après le début.")
    depot = agenda_svc.depot_agenda()
    if depot is None:
        return {"actif": False, "erreur": None, "evenements": []}
    try:
        return {
            "actif": True,
            "erreur": None,
            "evenements": agenda_svc.evenements_entre(depot, a, b),
        }
    except Exception as exc:  # serveur éteint, réseau : l'interface montre « agenda injoignable »
        return {"actif": True, "erreur": str(exc), "evenements": []}


# ─── Planificateur ───────────────────────────────────────────────────


@router.get("/plan")
def plan_du_jour(date: str | None = None) -> dict:
    """Sessions de travail placées par le planificateur ce jour-là (aujourd'hui par défaut)."""
    jour = _jour(date)
    with db_session() as conn:
        creneaux = planificateur.plan(conn, jour)
    return {
        "date": jour.isoformat(),
        "creneaux": creneaux,
        "erreur": None,
        "modifiable": jour >= today_local(),
    }


@router.post("/plan")
def planifier(date: str | None = None) -> dict:
    """(Re)place les tâches ouvertes dans les créneaux libres du jour ; les sessions partent dans
    le Calendrier à l'échange suivant. Un jour passé n'est pas replanifié."""
    jour = _jour(date)
    evenements, erreur = journee_svc.evenements_du_jour(jour)
    with db_session() as conn:
        creneaux = planificateur.planifier(conn, jour, now_local(), evenements)
    return {
        "date": jour.isoformat(),
        "creneaux": creneaux,
        "erreur": erreur,
        "modifiable": jour >= today_local(),
    }


@router.delete("/plan/creneaux/{creneau_id}")
def retirer_creneau(creneau_id: int) -> dict:
    """Retire une session du plan : sa tâche n'est plus placée ce jour-là."""
    with db_session() as conn:
        if not planificateur.retirer(conn, creneau_id):
            raise HTTPException(404, "Session introuvable.")
    return {"ok": True}


@router.get("/accueil")
def accueil() -> dict:
    """Données des cartes de l'accueil : tendance de concentration, phrases de sport,
    devoirs triés par date de rendu, to-do NLH (prochaines tâches et compte)."""
    return accueil_svc.cartes(today_local())


@router.post("/concentration/ajouter", status_code=201)
def ajouter_concentration(saisie: AjoutConcentration) -> dict:
    """Ajoute du temps de concentration à la main (session « manual » + journal du jour choisi,
    aujourd'hui par défaut). 422 si la durée sort de 1–720 min, si le domaine est inconnu ou
    si la date est illisible ou dans le futur. Renvoie l'état du jour choisi."""
    if saisie.domaine is not None and saisie.domaine not in objectifs_svc.DOMAINES:
        raise HTTPException(422, f"Domaine inconnu : {saisie.domaine!r}.")
    jour = _jour(saisie.date)
    try:
        ajout = concentration_svc.ajouter_manuel(
            now_local(), saisie.minutes, saisie.domaine, jour, saisie.debut
        )
    except concentration_svc.ConcentrationImpossible as exc:
        raise HTTPException(422, str(exc)) from exc
    jour = dt.date.fromisoformat(ajout["date"])
    return {
        **_etat_concentration(jour),
        "deja": bool(ajout.get("deja")),
        "accueil": accueil_svc.cartes(today_local()),
    }


@router.get("/concentration/courbe")
def courbe_concentration(jours: int = Query(default=30, ge=7, le=365)) -> dict:
    """Minutes de concentration par jour jusqu'à aujourd'hui (jours sans saisie = 0)."""
    return concentration_svc.courbe(today_local(), jours)


@router.patch("/projet-todo/{todo_id}")
def cocher_todo(todo_id: int, saisie: TacheMaj) -> dict:
    """Coche / décoche un point de la to-do NLH (ou d'un projet). 404 s'il n'existe pas."""
    if not projets_svc.cocher_todo_jarvis(todo_id, saisie.fait):
        raise HTTPException(404, "Tâche introuvable")
    return projets_svc.tableau(today_local())


# ─── Dictée vocale (Whisper, local) ──────────────────────────────────


@router.get("/dictee")
def etat_dictee() -> dict:
    """Disponibilité de la dictée. Ne charge pas le modèle : ouvrir l'app ne doit pas occuper le
    PC ; il se charge à la première dictée."""
    return {"disponible": dictee_svc.disponible(), "pret": dictee_svc.pret()}


@router.post("/dictee")
async def dicter(
    request: Request,
    note: str | None = Query(default=None, max_length=10),
    source: Literal["pc", "telephone", "tablette"] = "pc",
) -> dict:
    """Transcrit l'audio envoyé tel quel dans le corps (type `audio/*`) : {"texte": …}.

    Avec `note` (AAAA-MM-JJ ou `aujourdhui`), le texte est aussi ajouté à la note de ce jour, côté
    serveur : la réponse est alors l'état du jour, comme POST /cerveau/notes, plus `dictee` (le
    texte transcrit) ; rien entendu : {"texte": ""} et la note est inchangée. L'audio est gardé
    sur le PC avant la transcription, et celle-ci va au bout même si le navigateur abandonne.

    503 si la dictée est coupée ou Whisper absent, 422 si l'audio est vide, trop gros ou illisible.
    """
    jour = None if note is None else _jour(None if note == "aujourdhui" else note).isoformat()
    audio = await lire_audio(request)

    def dans_la_note(texte: str) -> dict:
        try:
            with db_session() as conn:
                note_svc.ajouter(conn, jour, texte, source)
        except note_svc.NoteInvalide as exc:
            raise dictee_svc.DicteeImpossible(str(exc)) from exc
        tri = note_svc.trier(jour)
        with db_session() as conn:
            return {**note_svc.etat_jour(conn, jour), "tri": tri}

    try:
        travail = dictee_svc.lancer(
            audio, request.headers.get("content-type", ""), dans_la_note if jour else None
        )
        # `shield` : si le navigateur coupe, la transcription et l'ajout à la note continuent.
        return await asyncio.shield(asyncio.wrap_future(travail))
    except dictee_svc.DicteeIndisponible as exc:
        raise HTTPException(503, str(exc)) from exc
    except dictee_svc.DicteeImpossible as exc:
        raise HTTPException(422, str(exc)) from exc


# ─── Journal des logs (lecture seule) et erreurs du navigateur ───────


class ErreurNavigateur(BaseModel):
    """Erreur JavaScript non gérée, envoyée par la page. Textes tronqués : pas de pavé."""

    message: str = Field(max_length=500)
    page: str | None = Field(default=None, max_length=200)  # chemin de la page, sans paramètres
    source: str | None = Field(default=None, max_length=300)
    ligne: int | None = None
    colonne: int | None = None
    pile: str | None = Field(default=None, max_length=4000)


_navigateur = logging.getLogger("jarvis.navigateur")
_envois: list[float] = []  # instants des derniers envois, pour limiter le débit
MAX_ENVOIS_MINUTE = 30


@router.get("/logs")
def lire_logs(
    niveau: str | None = Query(default=None), n: int = Query(default=200, ge=1, le=1000)
) -> dict:
    """Les `n` dernières entrées du journal (200 par défaut), filtrées par niveau."""
    if niveau is not None and niveau not in logs.NIVEAUX:
        raise HTTPException(422, "Niveau inconnu (ERROR, WARNING ou INFO).")
    return {
        "fichier": str(logs.chemin()),
        "entrees": logs.lire(n, niveau),
        "commandes": systeme_svc.commandes(),
    }


@router.post("/logs/navigateur", status_code=202)
def erreur_navigateur(erreur: ErreurNavigateur) -> dict:
    """Note une erreur JavaScript du navigateur. Au plus 30 par minute (une boucle d'erreurs
    ne doit pas remplir le disque) ; au-delà, l'erreur est ignorée sans échec."""
    maintenant = time.monotonic()
    _envois[:] = [t for t in _envois if maintenant - t < 60]
    if len(_envois) >= MAX_ENVOIS_MINUTE:
        return {"note": False}
    _envois.append(maintenant)

    def une_ligne(t: str) -> str:
        return " ".join(
            t.split()
        )  # pas de retour à la ligne : pas de fausse entrée dans le journal

    ou = f" ({une_ligne(erreur.source)}:{erreur.ligne}:{erreur.colonne})" if erreur.source else ""
    _navigateur.error(
        "%s%s sur %s%s",
        une_ligne(erreur.message),
        ou,
        une_ligne(erreur.page or "?"),
        "".join(f"\n  {ligne}" for ligne in erreur.pile.splitlines()) if erreur.pile else "",
    )
    return {"note": True}
