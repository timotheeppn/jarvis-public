-- Page Automatisations : routines planifiées (src/services/routines.py), méthodes apprises et
-- demandes d'évolution (src/services/apprentissage.py).
CREATE TABLE routines (
    id            INTEGER PRIMARY KEY,
    nom           TEXT NOT NULL,
    cle           TEXT NOT NULL UNIQUE,                -- nom en minuscules sans accents
    heure         TEXT NOT NULL,                       -- HH:MM
    jours         TEXT NOT NULL,                       -- « 0 » lundi à « 6 » dimanche, ex. « 06 » ; '' si jour_mois
    jour_mois     INTEGER CHECK (jour_mois BETWEEN 1 AND 31),  -- 31 : dernier jour du mois
    condition     TEXT,                                -- NULL : toujours
    etapes        TEXT NOT NULL,                       -- JSON : [{type, texte, dans_jours}]
    active        INTEGER NOT NULL DEFAULT 1,
    derniere_le   TEXT,                                -- dernier jour traité : une fois par jour
    dernier_compte TEXT,                               -- compte rendu du dernier passage
    cree_le       TEXT NOT NULL
);
CREATE TABLE methodes (
    id      INTEGER PRIMARY KEY,
    titre   TEXT NOT NULL,
    cle     TEXT NOT NULL UNIQUE,
    quand   TEXT NOT NULL,                             -- dans quel cas la suivre
    faire   TEXT NOT NULL,                             -- ce que Jarvis doit faire
    statut  TEXT NOT NULL DEFAULT 'proposee' CHECK (statut IN ('proposee', 'active', 'refusee')),
    cree_le TEXT NOT NULL
);
CREATE TABLE demandes (
    id      INTEGER PRIMARY KEY,
    titre   TEXT NOT NULL,
    cle     TEXT NOT NULL UNIQUE,
    genre   TEXT NOT NULL CHECK (genre IN ('evolution', 'correctif')),
    besoin  TEXT NOT NULL,
    faite   INTEGER NOT NULL DEFAULT 0,
    cree_le TEXT NOT NULL
);
