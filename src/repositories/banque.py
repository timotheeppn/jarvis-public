"""Requêtes sur `banque_connexions`, `banque_comptes` et `banque_transactions` (src/services/banque.py)."""

from __future__ import annotations

import sqlite3


def nouvelle_connexion(conn: sqlite3.Connection, banque: str, pays: str, etat: str) -> int:
    return int(
        conn.execute(
            "INSERT INTO banque_connexions (banque, pays, etat) VALUES (?, ?, ?)",
            (banque, pays, etat),
        ).lastrowid
    )


def connexion_par_etat(conn: sqlite3.Connection, etat: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM banque_connexions WHERE etat = ?", (etat,)).fetchone()


def connexion(conn: sqlite3.Connection, connexion_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM banque_connexions WHERE id = ?", (connexion_id,)).fetchone()


def autoriser(
    conn: sqlite3.Connection, connexion_id: int, session_id: str, valide_jusqua: str
) -> None:
    conn.execute(
        "UPDATE banque_connexions SET session_id = ?, valide_jusqua = ?, erreur = NULL WHERE id = ?",
        (session_id, valide_jusqua, connexion_id),
    )


def connexions(conn: sqlite3.Connection) -> list[dict]:
    """Connexions autorisées (les tentatives abandonnées n'ont pas de session)."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, banque, pays, valide_jusqua, releve_le, erreur, session_id "
            "FROM banque_connexions WHERE session_id IS NOT NULL ORDER BY banque"
        )
    ]


def oublier_tentatives(conn: sqlite3.Connection) -> None:
    """Tentatives de plus d'un jour jamais revenues de la banque."""
    conn.execute(
        "DELETE FROM banque_connexions WHERE session_id IS NULL "
        "AND cree_le < datetime('now', 'localtime', '-1 day')"
    )


def supprimer_connexion(conn: sqlite3.Connection, connexion_id: int) -> bool:
    return conn.execute("DELETE FROM banque_connexions WHERE id = ?", (connexion_id,)).rowcount > 0


def noter_releve(
    conn: sqlite3.Connection, connexion_id: int, quand: str, erreur: str | None
) -> None:
    if erreur is None:
        conn.execute(
            "UPDATE banque_connexions SET releve_le = ?, erreur = NULL WHERE id = ?",
            (quand, connexion_id),
        )
    else:
        conn.execute("UPDATE banque_connexions SET erreur = ? WHERE id = ?", (erreur, connexion_id))


def enregistrer_compte(
    conn: sqlite3.Connection,
    cle: str,
    uid: str,
    connexion_id: int,
    nom: str,
    iban_fin: str | None,
    devise: str,
) -> int:
    """Crée le compte, ou le rattache à la nouvelle connexion (consentement renouvelé)."""
    conn.execute(
        "INSERT INTO banque_comptes (cle, uid, connexion_id, nom, iban_fin, devise) VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (cle) DO UPDATE SET uid = excluded.uid, connexion_id = excluded.connexion_id, "
        "nom = excluded.nom, iban_fin = excluded.iban_fin, devise = excluded.devise",
        (cle, uid, connexion_id, nom, iban_fin, devise),
    )
    return int(conn.execute("SELECT id FROM banque_comptes WHERE cle = ?", (cle,)).fetchone()[0])


def comptes_de(conn: sqlite3.Connection, connexion_id: int) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM banque_comptes WHERE connexion_id = ?", (connexion_id,)
        )
    ]


def comptes(conn: sqlite3.Connection) -> list[dict]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT c.id, c.nom, c.iban_fin, c.devise, c.solde_centimes, c.solde_le, k.banque "
            "FROM banque_comptes c LEFT JOIN banque_connexions k ON k.id = c.connexion_id ORDER BY k.banque, c.nom"
        )
    ]


def noter_solde(conn: sqlite3.Connection, compte_id: int, centimes: int, quand: str) -> None:
    conn.execute(
        "UPDATE banque_comptes SET solde_centimes = ?, solde_le = ? WHERE id = ?",
        (centimes, quand, compte_id),
    )


def derniere_date(conn: sqlite3.Connection, compte_id: int) -> str | None:
    return conn.execute(
        "SELECT max(date_operation) FROM banque_transactions WHERE compte_id = ?", (compte_id,)
    ).fetchone()[0]


def ajouter_transaction(
    conn: sqlite3.Connection,
    compte_id: int,
    reference: str,
    date: str,
    centimes: int,
    libelle: str,
    marchand: str,
) -> int | None:
    """Id de la transaction, ou None si elle était déjà là (même compte, même référence)."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO banque_transactions "
        "(compte_id, reference, date_operation, montant_centimes, libelle, marchand) VALUES (?, ?, ?, ?, ?, ?)",
        (compte_id, reference, date, centimes, libelle, marchand),
    )
    return int(cur.lastrowid) if cur.rowcount else None


def transaction(conn: sqlite3.Connection, transaction_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM banque_transactions WHERE id = ?", (transaction_id,)
    ).fetchone()


def categorie_connue(conn: sqlite3.Connection, marchand: str) -> int | None:
    """Catégorie de la dernière dépense classée pour ce marchand, si elle est encore active."""
    r = conn.execute(
        "SELECT d.categorie_id FROM banque_transactions t JOIN budget_depenses d ON d.id = t.depense_id "
        "JOIN budget_categories c ON c.id = d.categorie_id "
        "WHERE t.marchand = ? AND c.actif = 1 ORDER BY t.date_operation DESC, t.id DESC LIMIT 1",
        (marchand,),
    ).fetchone()
    return r[0] if r else None


def lier_depense(conn: sqlite3.Connection, transaction_id: int, depense_id: int) -> None:
    conn.execute(
        "UPDATE banque_transactions SET depense_id = ? WHERE id = ?", (depense_id, transaction_id)
    )


def ignorer(conn: sqlite3.Connection, transaction_id: int) -> None:
    conn.execute("UPDATE banque_transactions SET ignoree = 1 WHERE id = ?", (transaction_id,))


def a_classer(conn: sqlite3.Connection, limite: int = 50) -> list[dict]:
    """Débits ni classés ni ignorés, les plus récents d'abord."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT t.id, t.date_operation, t.montant_centimes, t.libelle, c.nom AS compte "
            "FROM banque_transactions t JOIN banque_comptes c ON c.id = t.compte_id "
            "WHERE t.montant_centimes < 0 AND t.depense_id IS NULL AND t.ignoree = 0 "
            "ORDER BY t.date_operation DESC, t.id DESC LIMIT ?",
            (limite,),
        )
    ]
