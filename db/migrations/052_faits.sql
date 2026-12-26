-- Ce que Jarvis sait de la personne (page « Ce que Jarvis sait ») : rien n'est utilisé sans accord.
CREATE TABLE faits (
    id      INTEGER PRIMARY KEY,
    texte   TEXT NOT NULL,                             -- une phrase
    cle     TEXT NOT NULL UNIQUE,                      -- sans accents ni majuscules
    statut  TEXT NOT NULL DEFAULT 'proposee' CHECK (statut IN ('proposee', 'active', 'refusee')),
    cree_le TEXT NOT NULL                              -- AAAA-MM-JJ
);
