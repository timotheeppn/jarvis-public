"""SQL des pochettes de révision (`pochettes`, `pochette_elements`).

`conn` en premier argument, jamais de `commit` : le service décide des transactions.
"""

from __future__ import annotations

import sqlite3


def remplacer(
    conn: sqlite3.Connection, titre: str, matiere_cle: str | None, elements: list[dict]
) -> int:
    """Crée la pochette (celle du même titre créée le même jour est remplacée) ; son id."""
    conn.execute(
        "DELETE FROM pochettes WHERE lower(titre) = lower(?) "
        "AND date(cree_le) = date('now', 'localtime')",
        (titre,),
    )
    pid = conn.execute(
        "INSERT INTO pochettes (titre, matiere_cle) VALUES (?, ?)", (titre, matiere_cle)
    ).lastrowid
    conn.executemany(
        "INSERT INTO pochette_elements (pochette_id, genre, ref, titre, detail) "
        "VALUES (?, ?, ?, ?, ?)",
        [(pid, e["genre"], str(e["ref"]), e["titre"], e.get("detail")) for e in elements],
    )
    return pid


def lister(conn: sqlite3.Connection, limite: int = 30) -> list[dict]:
    """Pochettes, la plus récente d'abord, avec leurs éléments (fichiers disparus de l'index et
    tâches fermées retirés)."""
    pochettes = [
        dict(r)
        for r in conn.execute(
            "SELECT id, titre, matiere_cle, cree_le FROM pochettes ORDER BY id DESC LIMIT ?",
            (limite,),
        )
    ]
    for p in pochettes:
        p["elements"] = [
            dict(r)
            for r in conn.execute(
                "SELECT e.genre, e.ref, e.titre, e.detail FROM pochette_elements e "
                "LEFT JOIN savoirs_fichiers f ON e.genre = 'fichier' AND f.id = e.ref "
                "LEFT JOIN taches t ON e.genre = 'tache' AND t.id = e.ref "
                "WHERE e.pochette_id = ? "
                "AND (e.genre = 'note' OR f.id IS NOT NULL "
                "OR t.statut IN ('todo', 'en_cours')) ORDER BY e.id",
                (p["id"],),
            )
        ]
    return pochettes


def supprimer(conn: sqlite3.Connection, pochette_id: int) -> bool:
    conn.execute("DELETE FROM pochette_elements WHERE pochette_id = ?", (pochette_id,))
    return conn.execute("DELETE FROM pochettes WHERE id = ?", (pochette_id,)).rowcount > 0
