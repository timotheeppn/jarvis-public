"""Objectifs et tâches de la Forge (et de la page Objectifs de Jarvis)."""

from __future__ import annotations

import datetime as dt

from src.core import profil
from src.database.connection import db_session
from src.jarvis import compagnon
from src.repositories import objectifs as repo
from src.services import mesures as mesures_svc

# Domaines de Jarvis -> (libellé, pilier historique exigé par la table).
DOMAINES: dict[str, tuple[str, str]] = {
    "projet-perso": ("Projet perso", "FORGE"),
    "sport": ("Sport", "VIGUEUR"),
    "ecole": ("École", "LOGOS"),
    "finances": ("Finances", "SYSTEME"),
    "pilote": ("Pilote", "FORGE"),
    "autre": ("Autre", "RESONNANCE"),
}
_DOMAINE_DU_PILIER = {"FORGE": "projet-perso", "VIGUEUR": "sport", "LOGOS": "ecole"}
STATUTS = ("actif", "en_pause", "termine", "abandonne")


def domaines_visibles(objectifs: list[dict]) -> dict[str, str]:
    """Libellés des domaines proposés (objectifs, chrono) : sans ceux dont la page est cachée
    (`JARVIS_PAGES_MASQUEES`, ex. pilote), sauf si un objectif y est déjà rangé."""
    masquees = set(profil.pages_masquees())
    pris = {o.get("domaine") for o in objectifs}
    return {k: lib for k, (lib, _) in DOMAINES.items() if k not in masquees or k in pris}


class ObjectifInvalide(ValueError):
    """Saisie d'objectif ou de tâche refusée ; message montré à l'utilisateur (422)."""

    pass


def domaine_de(obj: dict) -> str:
    """Domaine de l'objectif ; les anciens objectifs (sans domaine) sont rangés d'après leur pilier."""
    return obj.get("domaine") or _DOMAINE_DU_PILIER.get(obj.get("pilier") or "", "autre")


def etat(obj: dict, jour: dt.date) -> str:
    """« ok », « retard » ou « depasse » : mêmes règles que les messages du compagnon."""
    if obj.get("statut") != "actif" or not obj.get("nb_taches"):
        return "ok"
    taches, temps = compagnon.avancement_objectif(obj, jour)
    if temps is None:
        return "ok"
    if temps >= 1 and taches < 1:
        return "depasse"
    return "retard" if temps - taches > compagnon.RETARD_TOLERE else "ok"


def _date(valeur: str | None, nom: str) -> str | None:
    """Date facultative `AAAA-MM-JJ` ; vide → None ; illisible → `ObjectifInvalide`."""
    if not valeur:
        return None
    try:
        return dt.date.fromisoformat(str(valeur).strip()).isoformat()
    except ValueError as exc:
        raise ObjectifInvalide(f"{nom} invalide : {valeur!r} (format AAAA-MM-JJ)") from exc


def _titre(valeur: str | None) -> str:
    """Titre obligatoire de 200 caractères au plus, espaces retirés."""
    titre = (valeur or "").strip()
    if not titre:
        raise ObjectifInvalide("Le titre est obligatoire.")
    if len(titre) > 200:
        raise ObjectifInvalide("Le titre fait plus de 200 caractères.")
    return titre


def _domaine(valeur: str | None) -> str:
    """Domaine dans la liste fermée `DOMAINES`, sinon `ObjectifInvalide`."""
    if valeur not in DOMAINES:
        raise ObjectifInvalide(f"Domaine inconnu : {valeur!r}.")
    return valeur


SEUIL_EN_BONNE_VOIE = (
    0.8  # objectif mesuré : sous 80 % de la cible sur 7 jours, il est « en retard »
)


def _mesure(code: str | None, cible) -> tuple[str | None, float | None]:
    """Mesure automatique facultative et sa cible (défaut de la mesure si absente)."""
    if not code:
        return None, None
    if code not in mesures_svc.MESURES:
        raise ObjectifInvalide(f"Mesure inconnue : {code!r}.")
    if cible is None:
        return code, float(mesures_svc.MESURES[code]["defaut"])
    try:
        cible = float(cible)
    except (TypeError, ValueError) as exc:
        raise ObjectifInvalide("Cible : nombre attendu.") from exc
    if not 0 < cible <= 1440:
        raise ObjectifInvalide("Cible : entre 1 et 1440.")
    return code, cible


def liste_jarvis(jour: dt.date) -> list[dict]:
    """Objectifs non abandonnés, avec domaine, compteurs, avancement et état.

    Objectif mesuré : avancement et état viennent de `mesures` (fenêtre de 7 jours), avec sa
    série pour la courbe ; les données du journal ne sont lues qu'une fois pour tous.
    """
    with db_session() as conn:
        objectifs = repo.avec_compteurs(conn)
    donnees = mesures_svc.series(jour) if any(o.get("mesure") for o in objectifs) else None
    out = []
    for o in objectifs:
        if o.get("mesure") in mesures_svc.MESURES:
            m = mesures_svc.mesurer(
                o["mesure"], o["cible"] or mesures_svc.MESURES[o["mesure"]]["defaut"], jour, donnees
            )
            out.append(
                {
                    "id": o["id"],
                    "titre": o["titre"],
                    "domaine": domaine_de(o),
                    "statut": o["statut"],
                    "date_cible": o["date_cible"],
                    "description": o["description"],
                    "nb_taches": o["nb_taches"],
                    "nb_faites": o["nb_faites"],
                    "avancement": m["avancement"],
                    "temps_ecoule": None,
                    "etat": "ok"
                    if m["avancement"] >= SEUIL_EN_BONNE_VOIE or m["valeur"] is None
                    else "retard",
                    "mesure": m,
                }
            )
            continue
        taches, temps = compagnon.avancement_objectif(o, jour)
        out.append(
            {
                "id": o["id"],
                "titre": o["titre"],
                "domaine": domaine_de(o),
                "statut": o["statut"],
                "date_cible": o["date_cible"],
                "description": o["description"],
                "nb_taches": o["nb_taches"],
                "nb_faites": o["nb_faites"],
                "avancement": round(taches, 3),
                "temps_ecoule": None if temps is None else round(temps, 3),
                "etat": etat(o, jour),
                "mesure": None,
            }
        )
    return out


def creer_jarvis(
    titre: str,
    domaine: str,
    date_cible: str | None,
    description: str | None,
    mesure: str | None = None,
    cible: float | None = None,
) -> int:
    """Crée un objectif depuis Jarvis et renvoie son id.

    Le pilier historique (colonne obligatoire de l'ancienne interface) est déduit du domaine,
    pour que l'objectif reste visible et cohérent dans les deux interfaces.
    """
    titre, domaine = _titre(titre), _domaine(domaine)
    mesure, cible = _mesure(mesure, cible)
    with db_session() as conn:
        oid = repo.inserer(
            conn,
            titre,
            DOMAINES[domaine][1],
            _date(date_cible, "Date cible"),
            (description or "").strip() or None,
            1,
            domaine,
        )
        if mesure:
            repo.modifier(conn, oid, {"mesure": mesure, "cible": cible})
        return oid


def modifier_jarvis(objectif_id: int, champs: dict) -> dict | None:
    """Modifie titre, domaine, date cible, description ou statut. None si l'objectif n'existe pas."""
    maj: dict = {}
    if "titre" in champs:
        maj["titre"] = _titre(champs["titre"])
    if "domaine" in champs:
        maj["domaine"] = _domaine(champs["domaine"])
        maj["pilier"] = DOMAINES[maj["domaine"]][1]
    if "date_cible" in champs:
        maj["date_cible"] = _date(champs["date_cible"], "Date cible")
    if "description" in champs:
        maj["description"] = (champs["description"] or "").strip() or None
    if "mesure" in champs:
        maj["mesure"], maj["cible"] = _mesure(champs["mesure"], champs.get("cible"))
    elif "cible" in champs:
        maj["cible"] = _mesure("seances_semaine", champs["cible"])[1]  # simple contrôle de bornes
    if "statut" in champs:
        if champs["statut"] not in STATUTS:
            raise ObjectifInvalide(f"Statut inconnu : {champs['statut']!r}.")
        maj["statut"] = champs["statut"]
    with db_session() as conn:
        if repo.un(conn, objectif_id) is None:
            return None
        repo.modifier(conn, objectif_id, maj)
        return repo.un(conn, objectif_id)


def taches_jarvis(objectif_id: int) -> list[dict] | None:
    """Tâches non annulées d'un objectif, ou None s'il n'existe pas."""
    with db_session() as conn:
        if repo.un(conn, objectif_id) is None:
            return None
        return repo.taches(conn, objectif_id)


def creer_tache_jarvis(objectif_id: int, titre: str, date_echeance: str | None) -> dict | None:
    """Ajoute une tâche (priorité basse) à un objectif ; None si l'objectif n'existe pas."""
    titre = _titre(titre)
    echeance = _date(date_echeance, "Échéance")
    with db_session() as conn:
        if repo.un(conn, objectif_id) is None:
            return None
        tid = repo.inserer_tache(conn, objectif_id, titre, 3, echeance)
        return repo.tache(conn, tid)


def taches_libres() -> list[dict]:
    """Tâches rattachées à aucun objectif (note du jour, devoirs et examens) : section « Tâches »."""
    with db_session() as conn:
        return repo.taches_libres(conn)


def creer_tache_libre(titre: str, date_echeance: str | None) -> dict:
    """Ajoute une tâche hors objectif (priorité basse, échéance facultative)."""
    titre = _titre(titre)
    echeance = _date(date_echeance, "Échéance")
    with db_session() as conn:
        return repo.tache(conn, repo.inserer_tache(conn, None, titre, 3, echeance))


def maj_tache_jarvis(
    tache_id: int,
    fait: bool | None,
    date_echeance: str | None = None,
    changer_echeance: bool = False,
) -> dict | None:
    """Coche / décoche (sert aussi à restaurer une tâche supprimée) et/ou change l'échéance
    (`changer_echeance`, None l'enlève : « Reporter »). None si la tâche n'existe pas."""
    echeance = _date(date_echeance, "Échéance") if changer_echeance else None
    with db_session() as conn:
        if repo.tache(conn, tache_id) is None:
            return None
        if fait is not None:
            repo.maj_statut_tache(conn, tache_id, fait)
        if changer_echeance:
            repo.maj_echeance_tache(conn, tache_id, echeance)
        return repo.tache(conn, tache_id)


def supprimer_tache_jarvis(tache_id: int) -> dict | None:
    """Annule la tâche et renvoie son état d'avant, pour pouvoir la restaurer."""
    with db_session() as conn:
        avant = repo.tache(conn, tache_id)
        if avant is None:
            return None
        repo.annuler_tache(conn, tache_id)
        return avant
