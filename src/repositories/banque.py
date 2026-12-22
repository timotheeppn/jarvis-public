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


def ignorer(conn: sqlite3.Connection, transaction_id: int, ignoree: bool) -> bool:
    """Marque (ou démarque) une opération qui n'est ni une dépense ni un revenu : virement entre
    ses comptes, vers un livret, remboursement… False si elle n'existe pas."""
    cur = conn.execute(
        "UPDATE banque_transactions SET ignoree = ? WHERE id = ?", (int(ignoree), transaction_id)
    )
    return cur.rowcount > 0


def totaux_mois(conn: sqlite3.Connection, mois: str) -> tuple[int, int]:
    """(débits, crédits) du mois en centimes positifs, opérations ignorées et débits déjà comptés
    comme dépenses (`depense_id`) exclus."""
    r = conn.execute(
        "SELECT coalesce(sum(CASE WHEN montant_centimes < 0 AND depense_id IS NULL "
        "THEN -montant_centimes END), 0), "
        "coalesce(sum(CASE WHEN montant_centimes > 0 THEN montant_centimes END), 0) "
        "FROM banque_transactions WHERE substr(date_operation, 1, 7) = ? AND ignoree = 0",
        (mois,),
    ).fetchone()
    return int(r[0]), int(r[1])


def operations_mois(conn: sqlite3.Connection, mois: str, limite: int = 8) -> list[dict]:
    """Plus grosses opérations du mois (débits et crédits), ignorées comprises, pour repérer
    ce qui n'est pas une vraie dépense ou un vrai revenu."""
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, date_operation, montant_centimes, libelle, ignoree FROM banque_transactions "
            "WHERE substr(date_operation, 1, 7) = ? AND depense_id IS NULL "
            "ORDER BY abs(montant_centimes) DESC, id DESC LIMIT ?",
            (mois, limite),
        )
    ]
