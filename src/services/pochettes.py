"""Pochettes de révision : Jarvis rassemble tout ce qui concerne une matière.

Demandée dans la discussion (« regroupe-moi tout sur AI05, je veux réviser », action `regrouper`
de src/cerveau/discussion.py), une pochette réunit :
- les fichiers de cours indexés de la matière, toutes années confondues (src/services/savoirs.py),
  et ceux dont le texte parle du sujet demandé ;
- les notes Markdown du coffre Obsidian dont le chemin cite la matière ;
- les tâches, devoirs et examens ouverts de la matière.
Elle se retrouve dans Base de connaissance › Pochettes (téléchargement, ouverture de la fiche
ou dans Obsidian).
Rien n'est copié ni déplacé : une pochette est une liste de liens. La supprimer ne touche à
aucun fichier.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from src.cerveau import resume
from src.database.connection import db_session
from src.repositories import pochettes as repo
from src.repositories import savoirs as savoirs_repo
from src.services import savoirs

FICHIERS_MAX = 150
RECHERCHE_MAX = 40
NOTES_MAX = 40
_GENERIQUES = set(
    "revision revisions reviser cours matiere pochette tout tous toutes concerne regroupe "
    "regrouper examen examens partiel final median".split()
)


def coffre() -> Path:
    """Dossier du coffre Obsidian (parent du dossier de Jarvis)."""
    return resume.dossier_obsidian().parent


def cle_connue(conn: sqlite3.Connection, matiere: str) -> str | None:
    """Clé de matière des Savoirs (« AI05 » → « ai05 », « Maths » → « math ») si des fichiers
    l'ont, sinon None."""
    cle = savoirs.cle_matiere(matiere.strip())
    if (
        cle
        and conn.execute(
            "SELECT 1 FROM savoirs_fichiers WHERE matiere_cle = ? LIMIT 1", (cle,)
        ).fetchone()
    ):
        return cle
    return None


def mots_du_sujet(sujet: str, cle: str | None) -> list[str]:
    """Mots à chercher dans le texte des fichiers : ceux du sujet, sans les mots génériques ni la
    matière elle-même."""
    mots = re.findall(r"[a-z0-9]{4,}", savoirs.sans_accents(sujet).lower())
    return [m for m in dict.fromkeys(mots) if m not in _GENERIQUES and m != cle][:8]


def notes_du_coffre(dossier: Path, cle: str, limite: int = NOTES_MAX) -> list[str]:
    """Chemins relatifs (« Cours/AI05/TD1.md ») des notes dont le chemin contient la clé."""
    if not dossier.is_dir():
        return []
    trouvees = []
    for f in sorted(dossier.rglob("*.md")):
        relatif = f.relative_to(dossier)
        if any(p.startswith(".") for p in relatif.parts):
            continue  # .obsidian, .trash
        if cle in re.sub(r"[^a-z0-9/]", "", savoirs.sans_accents(str(relatif)).lower()):
            trouvees.append(relatif.as_posix())
            if len(trouvees) >= limite:
                break
    return trouvees


def taches_de_la_matiere(conn: sqlite3.Connection, cle: str) -> list[dict]:
    """Tâches, devoirs et examens ouverts dont le titre ou le cours cite la matière."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT t.id, t.titre, t.date_echeance, t.genre FROM taches t "
            "LEFT JOIN cours_ecole c ON c.id = t.cours_id "
            "WHERE t.statut IN ('todo', 'en_cours') "
            "AND (instr(lower(t.titre), ?) > 0 OR lower(c.code) = ?) "
            "ORDER BY t.date_echeance IS NULL, t.date_echeance",
            (cle, cle),
        )
    ]


def regrouper(conn: sqlite3.Connection, sujet: str, matiere: str) -> dict:
    """Crée la pochette et renvoie {id, titre, fichiers, notes, taches} (nombres) ; id None si
    rien n'a été trouvé (aucune pochette vide n'est créée)."""
    cle = cle_connue(conn, matiere) or cle_connue(conn, sujet)
    elements: list[dict] = []
    vus: set[int] = set()

    def fichier(f: dict) -> None:
        if f["id"] not in vus:
            vus.add(f["id"])
            elements.append(
                {"genre": "fichier", "ref": f["id"], "titre": f["nom"], "detail": f["dossier"]}
            )

    if cle:
        for f in savoirs_repo.de_la_matiere(conn, cle, FICHIERS_MAX):
            fichier(f)
    mots = mots_du_sujet(f"{sujet} {matiere}", cle)
    if mots:
        try:
            requete = savoirs.requete_fts(mots, ou=not cle)  # avec une matière : tous les mots
            for f in savoirs_repo.rechercher(conn, requete, RECHERCHE_MAX):
                fichier(f)
        except sqlite3.OperationalError:
            pass  # requête FTS refusée : la pochette garde les fichiers de la matière
    n_fichiers = len(elements)
    notes = notes_du_coffre(coffre(), cle) if cle else []
    elements += [
        {"genre": "note", "ref": n, "titre": Path(n).stem, "detail": str(Path(n).parent)}
        for n in notes
    ]
    taches = taches_de_la_matiere(conn, cle) if cle else []
    elements += [
        {
            "genre": "tache",
            "ref": t["id"],
            "titre": t["titre"],
            "detail": (t["date_echeance"] or "")[:10] or None,
        }
        for t in taches
    ]
    titre = sujet.strip()[:120] or (matiere.strip() or "Pochette")
    pid = repo.remplacer(conn, titre, cle, elements) if elements else None  # rien : pas de pochette
    return {
        "id": pid,
        "titre": titre,
        "fichiers": n_fichiers,
        "notes": len(notes),
        "taches": len(taches),
    }


def liste() -> dict:
    """Pochettes pour la vue Pochettes de la Base de connaissance, et le nom du coffre (liens obsidian://)."""
    with db_session() as conn:
        return {"coffre": coffre().name, "pochettes": repo.lister(conn)}


def supprimer(pochette_id: int) -> bool:
    """Supprime la pochette (jamais les fichiers) ; False si elle n'existe pas."""
    with db_session() as conn:
        return repo.supprimer(conn, pochette_id)
