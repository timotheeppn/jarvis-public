-- Méthode de la semaine : mode P.A.C.E. et 3 priorités choisis à la revue du dimanche,
-- et sessions Pilotest notées (score). Ajouts seulement.
CREATE TABLE semaines (
    semaine      TEXT PRIMARY KEY,                 -- lundi de la semaine, AAAA-MM-JJ
    mode         TEXT NOT NULL DEFAULT 'nominal'
                  CHECK (mode IN ('nominal','plan_b','degrade','survie')),
    priorite_1   TEXT,
    priorite_2   TEXT,
    priorite_3   TEXT,
    fait_1       INTEGER NOT NULL DEFAULT 0,
    fait_2       INTEGER NOT NULL DEFAULT 0,
    fait_3       INTEGER NOT NULL DEFAULT 0,
    revue_le     TEXT,                             -- revue du dimanche faite (date et heure)
    maj_le       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE pilotest_sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    date       TEXT NOT NULL,                      -- AAAA-MM-JJ
    duree_min  INTEGER,
    score      REAL CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    notes      TEXT,
    cree_le    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX idx_pilotest_date ON pilotest_sessions(date);
