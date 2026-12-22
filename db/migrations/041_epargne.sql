-- Épargne de la page Finances (src/services/epargne.py), en centimes entiers :
-- livrets dont le solde est saisi à la main (la DSP2 n'oblige pas les banques à les partager),
-- projets (permis, voyage…) avec un montant visé, une date et les sommes mises de côté.
CREATE TABLE epargne_livrets (
    id             INTEGER PRIMARY KEY,
    nom            TEXT NOT NULL UNIQUE,
    solde_centimes INTEGER NOT NULL DEFAULT 0,
    maj_le         TEXT NOT NULL                       -- jour de la dernière saisie
);
CREATE TABLE epargne_projets (
    id             INTEGER PRIMARY KEY,
    nom            TEXT NOT NULL,
    cible_centimes INTEGER NOT NULL CHECK (cible_centimes > 0),
    date_cible     TEXT,                               -- AAAA-MM-JJ, facultative
    cree_le        TEXT NOT NULL,
    archive        INTEGER NOT NULL DEFAULT 0          -- projet fini ou abandonné : caché
);
CREATE TABLE epargne_mouvements (
    id               INTEGER PRIMARY KEY,
    projet_id        INTEGER NOT NULL REFERENCES epargne_projets(id) ON DELETE CASCADE,
    jour             TEXT NOT NULL,
    montant_centimes INTEGER NOT NULL CHECK (montant_centimes <> 0),  -- négatif : on reprend
    note             TEXT
);
CREATE INDEX idx_epargne_mouvements_projet ON epargne_mouvements(projet_id);
