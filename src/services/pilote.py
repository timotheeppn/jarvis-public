"""Projet pilote (fork Jarvis) : suivi des programmes cadets et du parcours pour devenir pilote."""

from __future__ import annotations

import datetime as dt

from src.database.connection import db_session
from src.jarvis.compagnon import DATE_LIMITE_PROCHE_J
from src.repositories import pilote as repo

STATUTS = (
    "À surveiller",
    "Candidature ouverte",
    "En préparation",
    "Candidature envoyée",
    "Sélections en cours",
    "Accepté",
    "Refusé",
    "Fermé",
)
STATUTS_CLOS = ("Refusé", "Fermé")
CATEGORIES_LIENS = ("Préparation", "Médical", "Autre")
_STATUTS_ACTIFS = {
    "Candidature ouverte",
    "En préparation",
    "Candidature envoyée",
    "Sélections en cours",
}


class SaisieInvalide(ValueError):
    pass


def _date(valeur) -> str | None:
    if valeur in (None, ""):
        return None
    if isinstance(valeur, dt.date):
        return valeur.isoformat()
    try:
        return dt.date.fromisoformat(str(valeur).strip()).isoformat()
    except ValueError as exc:
        raise SaisieInvalide(f"Date invalide : {valeur!r} (format AAAA-MM-JJ)") from exc


def _url(valeur) -> str | None:
    url = (valeur or "").strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url or None


def _texte(valeur) -> str | None:
    return (valeur or "").strip() or None


def _normaliser(valeurs: dict) -> dict:
    nom = (valeurs.get("nom") or "").strip()
    if not nom:
        raise SaisieInvalide("Le nom du programme est obligatoire")
    statut = valeurs.get("statut") or STATUTS[0]
    if statut not in STATUTS:
        raise SaisieInvalide(f"Statut inconnu : {statut!r}")
    url = _url(valeurs.get("url"))
    ouverture, limite = _date(valeurs.get("ouverture")), _date(valeurs.get("date_limite"))
    if ouverture and limite and limite < ouverture:
        raise SaisieInvalide("La date limite est avant l'ouverture")
    return {
        "nom": nom,
        "organisme": _texte(valeurs.get("organisme")),
        "pays": _texte(valeurs.get("pays")),
        "url": url,
        "statut": statut,
        "ouverture": ouverture,
        "date_limite": limite,
        "financement": _texte(valeurs.get("financement")),
        "langue": _texte(valeurs.get("langue")),
        "conditions": _texte(valeurs.get("conditions")),
        "notes": _texte(valeurs.get("notes")),
    }


def creer_programme(valeurs: dict) -> int:
    with db_session() as conn:
        return repo.creer_programme(conn, _normaliser(valeurs))


def ajouter_etape(programme_id: int | None, titre: str, echeance=None) -> int:
    if not titre.strip():
        raise SaisieInvalide("Le titre de l'étape est obligatoire")
    with db_session() as conn:
        return repo.ajouter_etape(conn, programme_id, titre.strip(), _date(echeance))


def cocher_etape(etape_id: int, fait: bool) -> None:
    with db_session() as conn:
        repo.cocher_etape(conn, etape_id, fait)


def supprimer_etape(etape_id: int) -> None:
    with db_session() as conn:
        repo.supprimer_etape(conn, etape_id)


def jours_restants(date_limite: str | None, aujourd_hui: dt.date) -> int | None:
    if not date_limite:
        return None
    return (dt.date.fromisoformat(date_limite) - aujourd_hui).days


def resume(progs: list[dict], parcours: list[dict]) -> dict:
    return {
        "programmes": len(progs),
        "actifs": sum(1 for p in progs if p["statut"] in _STATUTS_ACTIFS),
        "parcours_fait": sum(1 for e in parcours if e["fait"]),
        "parcours_total": len(parcours),
    }


def ajouter_lien(titre: str, url: str | None = None, categorie: str = "Autre", notes=None) -> int:
    if not (titre or "").strip():
        raise SaisieInvalide("Le titre du lien est obligatoire")
    if categorie not in CATEGORIES_LIENS:
        raise SaisieInvalide(f"Catégorie inconnue : {categorie!r}")
    with db_session() as conn:
        return repo.ajouter_lien(conn, titre.strip(), _url(url), categorie, _texte(notes))


def supprimer_lien(lien_id: int) -> None:
    with db_session() as conn:
        repo.supprimer_lien(conn, lien_id)


# ─── Page Pilote de Jarvis ───────────────────────────────────────────


def tableau(aujourd_hui: dt.date) -> dict:
    """Programmes (avec étapes, jours restants et badge « date limite proche »), parcours, liens."""
    with db_session() as conn:
        progs = repo.programmes(conn)
        for p in progs:
            p["etapes"] = repo.etapes(conn, p["id"])
            p["jours_restants"] = jours_restants(p.get("date_limite"), aujourd_hui)
            p["proche"] = (
                p["jours_restants"] is not None
                and 0 <= p["jours_restants"] <= DATE_LIMITE_PROCHE_J
                and p["statut"] not in ("Accepté", *STATUTS_CLOS)
            )
        parcours = repo.etapes(conn, None)
        liens_ = repo.liens(conn)
    return {
        "statuts": list(STATUTS),
        "statuts_clos": list(STATUTS_CLOS),
        "categories_liens": list(CATEGORIES_LIENS),
        "proche_j": DATE_LIMITE_PROCHE_J,
        "programmes": progs,
        "parcours": parcours,
        "liens": liens_,
        "resume": resume(progs, parcours),
    }


def changer_statut(programme_id: int, statut: str) -> bool:
    """Change seulement le statut (les autres champs sont gardés). False si inconnu."""
    with db_session() as conn:
        actuel = next((p for p in repo.programmes(conn) if p["id"] == programme_id), None)
        if actuel is None:
            return False
        repo.modifier_programme(conn, programme_id, _normaliser({**actuel, "statut": statut}))
        return True


def etape_existe(etape_id: int) -> bool:
    with db_session() as conn:
        return (
            conn.execute("SELECT 1 FROM pilote_etapes WHERE id = ?", (etape_id,)).fetchone()
            is not None
        )


def lien_existe(lien_id: int) -> bool:
    with db_session() as conn:
        return (
            conn.execute("SELECT 1 FROM pilote_liens WHERE id = ?", (lien_id,)).fetchone()
            is not None
        )


def programme_existe(programme_id: int) -> bool:
    with db_session() as conn:
        return (
            conn.execute("SELECT 1 FROM pilote_programmes WHERE id = ?", (programme_id,)).fetchone()
            is not None
        )
