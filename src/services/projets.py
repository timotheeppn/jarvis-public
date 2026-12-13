"""Suivi de projets : projet → phases ordonnées → tâches à cocher (tables projets*).

La phase courante d'un projet est la première phase (par `ordre`) qui compte encore au moins
une tâche non cochée. Les phases sans tâche sont ignorées pour ce calcul.
"""

from __future__ import annotations

from src.database.connection import db_session
from src.repositories import projets as repo
from src.services import journal as journal_svc

STATUTS = ("en_cours", "en_pause", "termine", "abandonne")


def changer_statut(projet_id: int, statut: str) -> None:
    if statut not in STATUTS:
        raise ValueError(f"Statut inconnu : {statut}")
    with db_session() as conn:
        repo.maj_statut(conn, projet_id, statut)


# ─── Page Projet perso de Jarvis ─────────────────────────────────────

NLH = "nlh"


class ProjetInvalide(ValueError):
    pass


def _texte(valeur: str | None, nom: str, maxi: int = 200) -> str:
    texte = (valeur or "").strip()
    if not texte:
        raise ProjetInvalide(f"{nom} : obligatoire.")
    if len(texte) > maxi:
        raise ProjetInvalide(f"{nom} : {maxi} caractères au plus.")
    return texte


def _url(valeur: str | None) -> str:
    url = (valeur or "").strip()
    if not url.startswith("https://") or len(url) <= len("https://") or " " in url:
        raise ProjetInvalide("L'adresse doit commencer par https:// (ex. https://example.com).")
    return url


def _cle(projet: str) -> str:
    """« nlh » ou l'id d'un projet existant (en texte)."""
    if projet == NLH:
        return NLH
    if not projet.isdigit():
        raise ProjetInvalide("Projet inconnu.")
    with db_session() as conn:
        if repo.un_projet(conn, int(projet)) is None:
            raise ProjetInvalide("Projet inconnu.")
    return projet


def details(projet: str) -> dict:
    with db_session() as conn:
        return {
            "liens": repo.liens(conn, projet),
            "notes": repo.notes(conn, projet),
            "todo": repo.todo(conn, projet),
        }


def tableau(jour) -> dict:
    """NLH (journal + liens + notes) puis les autres projets en cours ou en pause."""
    entrees = sorted(
        (
            e
            for e in journal_svc.historique(90, jour)
            if e.get("nlh_pct") is not None or e.get("nlh_avancement")
        ),
        key=lambda e: e["date_entry"],
    )
    aujourd_hui = journal_svc.lire(jour) or {}
    with db_session() as conn:
        autres = []
        for p in repo.liste_par_statut(conn, "en_cours") + repo.liste_par_statut(conn, "en_pause"):
            total, faites = repo.progression(conn, p["id"])
            phases = repo.phases_avec_progression(conn, p["id"])
            for ph in phases:
                ph["taches"] = repo.taches_de_phase(conn, ph["id"])
            autres.append({**p, "total": total, "faites": faites, "phases": phases})
    return {
        "nlh": {
            "avancement_jour": aujourd_hui.get("nlh_avancement"),
            "pct_jour": aujourd_hui.get("nlh_pct"),
            "pct_actuel": next(
                (e["nlh_pct"] for e in reversed(entrees) if e.get("nlh_pct") is not None), None
            ),
            "historique": [
                {
                    "date": e["date_entry"],
                    "pct": e.get("nlh_pct"),
                    "avancement": e.get("nlh_avancement"),
                }
                for e in entrees
            ],
            **details(NLH),
        },
        "projets": [{**p, **details(str(p["id"]))} for p in autres],
    }


def noter_nlh(jour, avancement: str | None, pct: int | None) -> None:
    """Avancée du jour et pourcentage NLH, enregistrés dans le journal (autres champs gardés)."""
    existant = journal_svc.lire(jour) or {}
    fusion = {k: existant.get(k) for k in journal_svc.normaliser({})}
    fusion["nlh_avancement"] = avancement
    fusion["nlh_pct"] = pct
    try:
        journal_svc.enregistrer(jour, fusion)
    except journal_svc.SaisieInvalide as exc:
        raise ProjetInvalide(str(exc)) from exc


def creer_projet_jarvis(titre: str, description: str | None, objectif_id: int | None) -> int:
    titre = _texte(titre, "Nom du projet")
    with db_session() as conn:
        if (
            objectif_id is not None
            and not conn.execute("SELECT 1 FROM objectifs WHERE id = ?", (objectif_id,)).fetchone()
        ):
            raise ProjetInvalide("Objectif lié introuvable.")
        return repo.inserer_projet(conn, titre, (description or "").strip() or None, objectif_id)


def ajouter_phase_jarvis(projet_id: int, titre: str) -> int:
    titre = _texte(titre, "Nom de la phase")
    _cle(str(projet_id))
    with db_session() as conn:
        return repo.inserer_phase(conn, projet_id, titre, None, None, None)


def ajouter_tache_jarvis(phase_id: int, libelle: str) -> int:
    libelle = _texte(libelle, "Tâche")
    with db_session() as conn:
        if repo.phase(conn, phase_id) is None:
            raise ProjetInvalide("Phase inconnue.")
        return repo.inserer_tache(conn, phase_id, libelle, False)


def cocher_tache_jarvis(tache_id: int, fait: bool) -> bool:
    with db_session() as conn:
        if not repo.tache_existe(conn, tache_id):
            return False
        repo.cocher_tache(conn, tache_id, fait)
        return True


def ajouter_lien_jarvis(projet: str, titre: str, url: str) -> int:
    cle, titre, url = _cle(projet), _texte(titre, "Libellé du lien"), _url(url)
    with db_session() as conn:
        return repo.ajouter_lien(conn, cle, titre, url)


def modifier_lien_jarvis(lien_id: int, titre: str | None, url: str | None) -> bool:
    with db_session() as conn:
        actuel = repo.lien(conn, lien_id)
        if actuel is None:
            return False
        repo.modifier_lien(
            conn,
            lien_id,
            _texte(titre, "Libellé du lien") if titre is not None else actuel["titre"],
            _url(url) if url is not None else actuel["url"],
        )
        return True


def supprimer_lien_jarvis(lien_id: int) -> bool:
    with db_session() as conn:
        return repo.supprimer_lien(conn, lien_id)


def ajouter_note_jarvis(projet: str, date_note: str, texte: str) -> int:
    cle, texte = _cle(projet), _texte(texte, "Note", 4000)
    with db_session() as conn:
        return repo.ajouter_note(conn, cle, date_note, texte)


def supprimer_note_jarvis(note_id: int) -> bool:
    with db_session() as conn:
        return repo.supprimer_note(conn, note_id)


def cocher_todo_jarvis(todo_id: int, fait: bool) -> bool:
    """Coche / décoche un point de la to-do d'un projet ; False s'il n'existe pas."""
    with db_session() as conn:
        return repo.cocher_todo(conn, todo_id, fait)
