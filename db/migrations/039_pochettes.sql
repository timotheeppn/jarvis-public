-- Pochettes de révision (src/services/pochettes.py) : ce que Jarvis rassemble sur une matière à
-- la demande de Tim (« regroupe-moi tout sur AI05 »), à retrouver sur la page Échanges.
CREATE TABLE pochettes (
    id          INTEGER PRIMARY KEY,
    titre       TEXT NOT NULL,
    matiere_cle TEXT,                              -- clé de matière des Savoirs (ai05, math…)
    cree_le     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE pochette_elements (
    id          INTEGER PRIMARY KEY,
    pochette_id INTEGER NOT NULL REFERENCES pochettes(id) ON DELETE CASCADE,
    genre       TEXT NOT NULL CHECK (genre IN ('fichier', 'note', 'tache')),
    ref         TEXT NOT NULL,                     -- id du fichier ou de la tâche, chemin de la note
    titre       TEXT NOT NULL,
    detail      TEXT                               -- dossier, échéance…
);
CREATE INDEX idx_pochette_elements ON pochette_elements(pochette_id);
