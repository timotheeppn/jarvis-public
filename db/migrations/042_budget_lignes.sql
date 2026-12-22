-- Lignes détaillées de la page Finances (src/services/budget.py), en centimes entiers :
-- revenus mensuels par source (categorie_id NULL : salaire, autres activités, aides…) et détail
-- d'un frais fixe (Logement → loyer, électricité ; Abonnements → Canal+, banque…). Une catégorie
-- qui a des lignes vaut leur somme ; sans ligne, son montant unique (plafond_centimes).
CREATE TABLE budget_lignes (
    id               INTEGER PRIMARY KEY,
    categorie_id     INTEGER REFERENCES budget_categories(id) ON DELETE CASCADE,
    nom              TEXT NOT NULL,
    montant_centimes INTEGER NOT NULL DEFAULT 0 CHECK (montant_centimes >= 0),
    ordre            INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_budget_lignes_categorie ON budget_lignes(categorie_id);

INSERT INTO budget_lignes (categorie_id, nom, ordre) VALUES (NULL, 'Salaire', 1), (NULL, 'Autres activités', 2), (NULL, 'Aides', 3);
