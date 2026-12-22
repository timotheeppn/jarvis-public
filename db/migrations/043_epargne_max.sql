-- Épargne possible (src/services/epargne.py) : le maximum qu'on veut mettre de côté chaque mois
-- pour ses projets. Une seule ligne ; absente ou NULL : tout ce qui reste après les frais fixes.
CREATE TABLE epargne_reglages (
    id                    INTEGER PRIMARY KEY CHECK (id = 1),
    max_mensuel_centimes  INTEGER CHECK (max_mensuel_centimes IS NULL OR max_mensuel_centimes >= 0)
);
