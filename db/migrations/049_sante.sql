-- Données de l'app Santé de l'iPhone (src/services/sante.py, scripts/import_sante.py).
-- Une valeur par jour et par mesure, calculée à partir de l'export.
CREATE TABLE sante_jours (
    date      TEXT NOT NULL,                           -- AAAA-MM-JJ, heure locale
    mesure    TEXT NOT NULL,                           -- clé de MESURES (src/services/sante.py)
    valeur    REAL NOT NULL,
    unite     TEXT NOT NULL,
    source    TEXT NOT NULL,                           -- « Apple Watch », « iPhone + Apple Watch »…
    export_le INTEGER NOT NULL,                        -- date de l'export (secondes UTC) : un vieux n'écrase pas un récent
    PRIMARY KEY (date, mesure)
) WITHOUT ROWID;
-- Ce que l'import a écrit dans le journal : évite les doublons et permet d'annuler.
CREATE TABLE sante_journal (
    genre      TEXT NOT NULL CHECK (genre IN ('seance', 'poids')),
    debut      INTEGER NOT NULL,                       -- secondes UTC
    fin        INTEGER NOT NULL,
    date_entry TEXT NOT NULL,
    categorie  TEXT,                                   -- séance, telle qu'écrite dans journal_seances
    duree_min  INTEGER,
    notes      TEXT,
    poids_kg   REAL,
    jour_cree  INTEGER NOT NULL DEFAULT 0,             -- 1 : le jour n'existait pas dans le journal
    PRIMARY KEY (genre, debut)
);
