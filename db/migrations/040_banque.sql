-- Comptes bancaires reliés par Enable Banking (src/services/banque.py), en lecture seule :
-- connexions (consentement donné à la banque), comptes et transactions, en centimes entiers.
CREATE TABLE banque_connexions (
    id             INTEGER PRIMARY KEY,
    banque         TEXT NOT NULL,
    pays           TEXT NOT NULL,
    etat           TEXT NOT NULL UNIQUE,              -- « state » envoyé à la banque, revient au retour
    session_id     TEXT UNIQUE,                       -- vide tant que la banque n'a pas répondu
    valide_jusqua  TEXT,                              -- fin du consentement (ISO 8601)
    cree_le        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    releve_le      TEXT,                              -- dernière relève réussie
    erreur         TEXT                               -- dernière erreur de relève, en clair
);

CREATE TABLE banque_comptes (
    id              INTEGER PRIMARY KEY,
    cle             TEXT NOT NULL UNIQUE,             -- identification_hash : stable d'une connexion à l'autre
    uid             TEXT NOT NULL,                    -- identifiant du compte dans la connexion en cours
    connexion_id    INTEGER REFERENCES banque_connexions(id) ON DELETE SET NULL,
    nom             TEXT NOT NULL,
    iban_fin        TEXT,                             -- 4 derniers caractères de l'IBAN
    devise          TEXT NOT NULL DEFAULT 'EUR',
    solde_centimes  INTEGER,
    solde_le        TEXT
);

CREATE TABLE banque_transactions (
    id                INTEGER PRIMARY KEY,
    compte_id         INTEGER NOT NULL REFERENCES banque_comptes(id) ON DELETE CASCADE,
    reference         TEXT NOT NULL,                  -- entry_reference de la banque, ou empreinte
    date_operation    TEXT NOT NULL,                  -- AAAA-MM-JJ
    montant_centimes  INTEGER NOT NULL,               -- négatif : débit
    libelle           TEXT NOT NULL,
    marchand          TEXT NOT NULL,                  -- clé de rapprochement (« carrefour »)
    depense_id        INTEGER REFERENCES budget_depenses(id) ON DELETE SET NULL,
    ignoree           INTEGER NOT NULL DEFAULT 0,
    UNIQUE (compte_id, reference)
);
CREATE INDEX idx_banque_transactions_date ON banque_transactions(date_operation);
CREATE INDEX idx_banque_transactions_marchand ON banque_transactions(marchand);
