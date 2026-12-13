-- Savoirs : index des fichiers de cours (dossiers JARVIS_SAVOIRS_DOSSIERS, lus sans jamais écrire)
-- et recherche plein texte (FTS5). Ajouts seulement.
CREATE TABLE savoirs_fichiers (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    racine       TEXT NOT NULL,                    -- dossier racine indexé (chemin absolu)
    chemin       TEXT NOT NULL,                    -- relatif à la racine, séparé par « / »
    dossier      TEXT NOT NULL,                    -- dossier relatif ('' à la racine)
    nom          TEXT NOT NULL,
    extension    TEXT NOT NULL,                    -- en minuscules, sans le point
    genre        TEXT NOT NULL,                    -- pdf, image, code, texte, document, autre
    periode      TEXT,                             -- semestre ou année (GI03, PT…), déduit des dossiers
    matiere      TEXT,                             -- AI38, Maths…, déduite des dossiers
    matiere_cle  TEXT,                             -- matière comparable d'une année à l'autre
    taille       INTEGER NOT NULL,                 -- octets
    modifie_le   TEXT NOT NULL,                    -- date de modification du fichier
    texte        TEXT,                             -- texte extrait (tronqué), NULL si aucun
    indexe_le    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (racine, chemin)
);
CREATE INDEX idx_savoirs_dossier ON savoirs_fichiers(racine, dossier);
CREATE INDEX idx_savoirs_matiere ON savoirs_fichiers(matiere_cle);

CREATE TABLE savoirs_racines (
    racine       TEXT PRIMARY KEY,                 -- chemin absolu
    parcouru_le  TEXT NOT NULL                     -- dernier parcours complet
);

CREATE VIRTUAL TABLE savoirs_recherche USING fts5(
    nom, chemin, texte,
    content='savoirs_fichiers', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER savoirs_fichiers_ai AFTER INSERT ON savoirs_fichiers BEGIN
    INSERT INTO savoirs_recherche(rowid, nom, chemin, texte)
    VALUES (new.id, new.nom, new.chemin, new.texte);
END;

CREATE TRIGGER savoirs_fichiers_ad AFTER DELETE ON savoirs_fichiers BEGIN
    INSERT INTO savoirs_recherche(savoirs_recherche, rowid, nom, chemin, texte)
    VALUES ('delete', old.id, old.nom, old.chemin, old.texte);
END;

CREATE TRIGGER savoirs_fichiers_au AFTER UPDATE ON savoirs_fichiers BEGIN
    INSERT INTO savoirs_recherche(savoirs_recherche, rowid, nom, chemin, texte)
    VALUES ('delete', old.id, old.nom, old.chemin, old.texte);
    INSERT INTO savoirs_recherche(rowid, nom, chemin, texte)
    VALUES (new.id, new.nom, new.chemin, new.texte);
END;
