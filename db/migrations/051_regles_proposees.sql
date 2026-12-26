-- Règles que Jarvis propose d'après les habitudes (src/services/habitudes.py) : rien ne change sans accord.
CREATE TABLE regles_proposees (
    id      INTEGER PRIMARY KEY,
    cle     TEXT NOT NULL,                             -- REGLAGES de src/cerveau/regles.py
    valeur  TEXT NOT NULL,
    raison  TEXT NOT NULL,
    statut  TEXT NOT NULL DEFAULT 'proposee' CHECK (statut IN ('proposee', 'acceptee', 'refusee')),
    cree_le TEXT NOT NULL,                             -- AAAA-MM-JJ
    UNIQUE (cle, valeur)
);
