"""SQL de l'index des savoirs (`savoirs_fichiers`, recherche FTS5 `savoirs_recherche`).

`conn` en premier argument, jamais de `commit` : le service décide des transactions.
La table de recherche est tenue à jour par les déclencheurs de `db/schema.sql`.
"""

from __future__ import annotations

import sqlite3

# Marqueurs des mots trouvés dans un extrait (`snippet`) : caractères de contrôle, absents d'un
# texte extrait, que l'interface remplace par un surlignage.
DEBUT_MARQUE, FIN_MARQUE = "\x02", "\x03"

COLONNES = (
    "racine",
    "chemin",
    "dossier",
    "nom",
    "extension",
    "genre",
    "periode",
    "matiere",
    "matiere_cle",
    "taille",
    "modifie_le",
    "texte",
)
_COURTES = "f.id, f.racine, f.chemin, f.dossier, f.nom, f.extension, f.genre, f.periode, f.matiere, f.taille, f.modifie_le"


def connus(conn: sqlite3.Connection, racine: str) -> dict[str, tuple[int, str]]:
    """Fichiers déjà indexés d'une racine : chemin → (taille, date de modification)."""
    return {
        r[0]: (r[1], r[2])
        for r in conn.execute(
            "SELECT chemin, taille, modifie_le FROM savoirs_fichiers WHERE racine = ?", (racine,)
        )
    }


def enregistrer(conn: sqlite3.Connection, fiche: dict) -> None:
    """Ajoute ou met à jour un fichier (clé : racine + chemin)."""
    valeurs = [fiche.get(c) for c in COLONNES]
    maj = ", ".join(f"{c} = excluded.{c}" for c in COLONNES[2:])
    conn.execute(
        f"INSERT INTO savoirs_fichiers ({', '.join(COLONNES)}) VALUES ({', '.join('?' * len(COLONNES))}) "
        f"ON CONFLICT (racine, chemin) DO UPDATE SET {maj}, indexe_le = datetime('now', 'localtime')",
        valeurs,
    )


def supprimer_chemins(conn: sqlite3.Connection, racine: str, chemins: set[str]) -> int:
    conn.executemany(
        "DELETE FROM savoirs_fichiers WHERE racine = ? AND chemin = ?",
        [(racine, c) for c in chemins],
    )
    return len(chemins)


def oublier_racines_sauf(conn: sqlite3.Connection, racines: list[str]) -> int:
    """Retire de l'index les racines qui ne sont plus réglées. Une racine réglée mais absente
    (disque débranché) garde ses fichiers : ils reviennent quand le disque revient."""
    trous = ", ".join("?" * len(racines)) or "''"
    n = conn.execute(
        f"DELETE FROM savoirs_fichiers WHERE racine NOT IN ({trous})", racines
    ).rowcount
    conn.execute(f"DELETE FROM savoirs_racines WHERE racine NOT IN ({trous})", racines)
    return n


def marquer_parcours(conn: sqlite3.Connection, racine: str, quand: str) -> None:
    conn.execute(
        "INSERT INTO savoirs_racines (racine, parcouru_le) VALUES (?, ?) "
        "ON CONFLICT (racine) DO UPDATE SET parcouru_le = excluded.parcouru_le",
        (racine, quand),
    )


def etat_racines(conn: sqlite3.Connection) -> dict[str, dict]:
    """Par racine : nombre de fichiers et date du dernier parcours complet."""
    etat: dict[str, dict] = {
        r[0]: {"nb": 0, "parcouru_le": r[1]}
        for r in conn.execute("SELECT racine, parcouru_le FROM savoirs_racines")
    }
    for racine, nb in conn.execute("SELECT racine, count(*) FROM savoirs_fichiers GROUP BY racine"):
        etat.setdefault(racine, {"nb": 0, "parcouru_le": None})["nb"] = nb
    return etat


def sous_dossiers(conn: sqlite3.Connection, racine: str, dossier: str) -> list[tuple[str, int]]:
    """Dossiers (relatifs) qui contiennent des fichiers, à l'intérieur de `dossier`, avec leur
    nombre de fichiers directs."""
    prefixe = f"{dossier}/" if dossier else ""
    return [
        (r[0], r[1])
        for r in conn.execute(
            "SELECT dossier, count(*) FROM savoirs_fichiers "
            "WHERE racine = ? AND dossier != ? AND substr(dossier, 1, ?) = ? GROUP BY dossier",
            (racine, dossier, len(prefixe), prefixe),
        )
    ]


def fichiers_du_dossier(conn: sqlite3.Connection, racine: str, dossier: str) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            f"SELECT {_COURTES} FROM savoirs_fichiers f WHERE racine = ? AND dossier = ? "
            "ORDER BY nom COLLATE NOCASE",
            (racine, dossier),
        )
    ]


def fichier(conn: sqlite3.Connection, fichier_id: int) -> dict | None:
    r = conn.execute(
        f"SELECT {_COURTES}, f.matiere_cle, f.texte FROM savoirs_fichiers f WHERE id = ?",
        (fichier_id,),
    ).fetchone()
    return dict(r) if r else None


def signature(conn: sqlite3.Connection) -> tuple:
    """Change dès qu'un fichier est ajouté, relu ou retiré de l'index."""
    return tuple(
        conn.execute(
            "SELECT count(*), max(id), max(indexe_le), sum(taille) FROM savoirs_fichiers"
        ).fetchone()
    )


def pour_galaxie(conn: sqlite3.Connection, debut: int) -> list[dict]:
    """Fichiers rangés dans une matière, avec le début de leur texte (pour les notions)."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, nom, genre, periode, matiere, matiere_cle, modifie_le, substr(texte, 1, ?) AS debut "
            "FROM savoirs_fichiers WHERE matiere IS NOT NULL",
            (debut,),
        )
    ]


def voisins_du_dossier(conn: sqlite3.Connection, f: dict, limite: int) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            f"SELECT {_COURTES} FROM savoirs_fichiers f WHERE racine = ? AND dossier = ? AND id != ? "
            "ORDER BY nom COLLATE NOCASE LIMIT ?",
            (f["racine"], f["dossier"], f["id"], limite),
        )
    ]


def meme_matiere(conn: sqlite3.Connection, f: dict, limite: int) -> list[dict]:
    """Fichiers de la même matière rangés ailleurs : d'abord dans une autre période (autre
    semestre, autre année), puis dans d'autres dossiers de la même."""
    if not f.get("matiere_cle"):
        return []
    return [
        dict(r)
        for r in conn.execute(
            f"SELECT {_COURTES} FROM savoirs_fichiers f "
            "WHERE matiere_cle = ? AND NOT (racine = ? AND dossier = ?) "
            "ORDER BY (racine = ? AND periode IS ?), genre != 'pdf', modifie_le DESC LIMIT ?",
            (f["matiere_cle"], f["racine"], f["dossier"], f["racine"], f["periode"], limite),
        )
    ]


def rechercher(
    conn: sqlite3.Connection,
    requete_fts: str,
    limite: int,
    jetons: int = 16,
    sauf_dossier: tuple[str, str] | None = None,
    sauf_id: int | None = None,
) -> list[dict]:
    """Fichiers qui répondent à une requête FTS5, les plus pertinents d'abord (bm25, le nom
    compte plus que le texte), avec un extrait autour des mots trouvés (`extrait`)."""
    filtres, params = "", [requete_fts]
    if sauf_dossier:
        filtres += " AND NOT (f.racine = ? AND f.dossier = ?)"
        params += list(sauf_dossier)
    if sauf_id is not None:
        filtres += " AND f.id != ?"
        params.append(sauf_id)
    params.append(limite)
    return [
        dict(r)
        for r in conn.execute(
            f"SELECT {_COURTES}, snippet(savoirs_recherche, -1, '{DEBUT_MARQUE}', '{FIN_MARQUE}', '…', {jetons}) AS extrait "
            "FROM savoirs_recherche JOIN savoirs_fichiers f ON f.id = savoirs_recherche.rowid "
            f"WHERE savoirs_recherche MATCH ?{filtres} "
            "ORDER BY bm25(savoirs_recherche, 10.0, 3.0, 1.0) LIMIT ?",
            params,
        )
    ]


def de_la_matiere(conn: sqlite3.Connection, cle: str, limite: int) -> list[dict]:
    """Fichiers d'une matière, toutes périodes : la plus récente d'abord, PDF en tête."""
    return [
        dict(r)
        for r in conn.execute(
            f"SELECT {_COURTES} FROM savoirs_fichiers f WHERE matiere_cle = ? "
            "ORDER BY periode IS NULL, periode DESC, genre != 'pdf', dossier, nom COLLATE NOCASE "
            "LIMIT ?",
            (cle, limite),
        )
    ]


def matieres(conn: sqlite3.Connection, limite: int = 80) -> list[tuple[str, str, int]]:
    """(clé, nom affiché le plus courant, nombre de fichiers) des matières indexées."""
    return [
        (r[0], r[1], r[2])
        for r in conn.execute(
            "SELECT matiere_cle, max(matiere), count(*) FROM savoirs_fichiers "
            "WHERE matiere_cle IS NOT NULL GROUP BY matiere_cle ORDER BY count(*) DESC LIMIT ?",
            (limite,),
        )
    ]
