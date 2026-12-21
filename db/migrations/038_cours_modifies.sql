-- Cours de l'emploi du temps déplacés, annulés ou changés de salle (src/services/emploi_du_temps.py).
-- Les fichiers .ics ne sont jamais réécrits : une ligne par séance touchée, appliquée à la lecture.
-- Une séance se reconnaît à l'UID de son événement, au jour et à l'heure prévus par le fichier.
CREATE TABLE cours_modifies (
    id             INTEGER PRIMARY KEY,
    uid            TEXT NOT NULL,
    date_origine   TEXT NOT NULL,                  -- AAAA-MM-JJ prévu par le fichier
    debut_origine  TEXT NOT NULL,                  -- HH:MM prévu par le fichier
    titre          TEXT NOT NULL,                  -- « AI09 (Cours) », pour les comptes rendus
    annule         INTEGER NOT NULL DEFAULT 0,
    date           TEXT,                           -- nouveau jour, heures et salle (déplacé)
    debut          TEXT,
    fin            TEXT,
    lieu           TEXT,
    source         TEXT,                           -- « discussion » ou « mail de … »
    cree_le        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (uid, date_origine, debut_origine)
);
