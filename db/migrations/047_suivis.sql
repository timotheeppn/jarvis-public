-- Suivis libres (src/services/suivis.py) : champs créés par Tim en discutant, sans code.
CREATE TABLE suivis (
    id      INTEGER PRIMARY KEY,
    nom     TEXT NOT NULL,
    cle     TEXT NOT NULL UNIQUE,                      -- nom en minuscules sans accents
    genre   TEXT NOT NULL CHECK (genre IN ('nombre', 'duree', 'oui_non', 'texte')),
    unite   TEXT,                                      -- « tasses », « pages » (genre nombre)
    cree_le TEXT NOT NULL,
    archive INTEGER NOT NULL DEFAULT 0                 -- arrêté : caché, valeurs gardées
);
CREATE TABLE suivi_valeurs (
    suivi_id INTEGER NOT NULL REFERENCES suivis(id) ON DELETE CASCADE,
    date     TEXT NOT NULL,                            -- AAAA-MM-JJ
    valeur   REAL,                                     -- nombre, minutes, ou 1 (oui) / 0 (non)
    texte    TEXT,                                     -- genre texte
    PRIMARY KEY (suivi_id, date),
    CHECK ((valeur IS NULL) <> (texte IS NULL))
);
CREATE INDEX idx_suivi_valeurs_date ON suivi_valeurs(date);
