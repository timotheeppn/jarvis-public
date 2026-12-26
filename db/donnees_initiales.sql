-- Données de départ d'une base NEUVE (exécutées une fois par init-db, après schema.sql) :
-- minuteur, liens des projets, catégories du budget et
-- to-do d'un projet perso d'exemple (à remplacer par le tien). Une base existante n'est jamais touchée par ce fichier.
INSERT INTO "minuteur_etat" VALUES(1,'inactif',NULL,NULL,NULL,NULL,25,5,0,0,NULL,NULL,0,NULL);
INSERT INTO "projet_liens" VALUES(1,'nlh','Messagerie','https://mail.example.com',1);
INSERT INTO "projet_liens" VALUES(2,'nlh','Hébergeur (espace client)','https://hebergeur.example.com',2);
INSERT INTO "projet_liens" VALUES(3,'nlh','Boutique (admin)','https://admin.example.com',3);
INSERT INTO "projet_liens" VALUES(4,'nlh','Site du projet','https://example.com',4);
INSERT INTO "projet_liens" VALUES(5,'nlh','Notes du projet','https://notes.example.com',5);
INSERT INTO "budget_categories" VALUES(1,'Logement',0,1,1);
INSERT INTO "budget_categories" VALUES(2,'Courses',0,2,1);
INSERT INTO "budget_categories" VALUES(3,'Transport',0,3,1);
INSERT INTO "budget_categories" VALUES(4,'Sorties',0,4,1);
INSERT INTO "budget_categories" VALUES(5,'Abonnements',0,5,1);
INSERT INTO "budget_categories" VALUES(6,'Santé',0,6,1);
INSERT INTO "budget_categories" VALUES(7,'Shopping',0,7,1);
INSERT INTO "budget_categories" VALUES(8,'Autre',0,8,1);
INSERT INTO "projet_todo" VALUES(1,'nlh','1. Bases',1,'Choisir le statut légal et obtenir un numéro SIRET',0);
INSERT INTO "projet_todo" VALUES(2,'nlh','1. Bases',2,'Écrire en une phrase ce que le projet apporte et à qui',0);
INSERT INTO "projet_todo" VALUES(3,'nlh','1. Bases',3,'Ouvrir un compte bancaire dédié au projet',0);
INSERT INTO "projet_todo" VALUES(4,'nlh','2. Premier site',4,'Choisir un nom de domaine et l''acheter',1);
INSERT INTO "projet_todo" VALUES(5,'nlh','2. Premier site',5,'Publier une page d''accueil simple avec un contact',1);
INSERT INTO "projet_todo" VALUES(6,'nlh','2. Premier site',6,'Rédiger les mentions légales',0);
INSERT INTO "projet_todo" VALUES(7,'nlh','3. Premiers clients',7,'Lister 20 personnes à qui en parler',1);
INSERT INTO "projet_todo" VALUES(8,'nlh','3. Premiers clients',8,'Faire 5 entretiens et noter ce qui revient',0);
INSERT INTO "projet_todo" VALUES(9,'nlh','3. Premiers clients',9,'Proposer une première offre à 3 personnes',0);
INSERT INTO "projet_todo" VALUES(10,'nlh','4. Suivi',10,'Choisir 3 chiffres à suivre chaque semaine',0);
INSERT INTO "projet_todo" VALUES(11,'nlh','4. Suivi',11,'Faire le point du dimanche dans la revue de Jarvis',0);
INSERT INTO "projet_todo" VALUES(12,'nlh','4. Suivi',12,'Fêter la première vente',0);

INSERT INTO budget_lignes (categorie_id, nom, ordre) VALUES (NULL, 'Salaire', 1), (NULL, 'Autres activités', 2), (NULL, 'Aides', 3);
