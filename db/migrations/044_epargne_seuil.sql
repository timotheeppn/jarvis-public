-- Seuil des livrets (src/services/plan_epargne.py) : sous ce montant on ne touche plus à
-- l'épargne. Ce qui dépasse est disponible pour les projets ; en dessous, ce qui reste chaque
-- mois remet d'abord les livrets à niveau. 1 000 € par défaut.
ALTER TABLE epargne_reglages ADD COLUMN seuil_centimes INTEGER NOT NULL DEFAULT 100000
    CHECK (seuil_centimes >= 0);
