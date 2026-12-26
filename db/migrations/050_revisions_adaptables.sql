-- Plan de révisions adapté à ce qui est vraiment fait (src/services/revisions.py).
-- Chaque séance créée garde son jour, son UV et sa durée : le plan recalculé n'est plus celui du fichier.
ALTER TABLE revisions_taches ADD COLUMN jour TEXT;
ALTER TABLE revisions_taches ADD COLUMN uv TEXT;
ALTER TABLE revisions_taches ADD COLUMN minutes INTEGER;
UPDATE revisions_taches SET jour =
    (SELECT substr(t.date_echeance, 1, 10) FROM taches t WHERE t.id = tache_id);
-- « J'ai fait 1 h de maths hier » : le total du jour pour une UV, hors séances cochées.
CREATE TABLE revisions_faites (
    uv      TEXT NOT NULL,
    date    TEXT NOT NULL,                             -- AAAA-MM-JJ
    minutes INTEGER NOT NULL CHECK (minutes > 0),
    PRIMARY KEY (uv, date)
) WITHOUT ROWID;
-- Règles que Tim a changées (REGLAGES de src/cerveau/regles.py) ; absente : valeur par défaut.
CREATE TABLE regles_valeurs (
    cle    TEXT PRIMARY KEY,
    valeur TEXT NOT NULL,
    maj_le TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
) WITHOUT ROWID;
