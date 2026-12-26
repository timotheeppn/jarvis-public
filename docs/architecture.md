# Architecture

```
 iPhone / iPad (Tailscale)        ┌────────────── PC Linux, tout sur 127.0.0.1 ──────────────┐
 navigateur du PC  ───────────────▶ web/  Next.js (8520)                                       │
                                  │   pages (app/), composants, relais app/api/jarvis/ ──┐   │
                                  │                       ajoute le jeton JARVIS_API_TOKEN│
                                  │                                                      ▼   │
                                  │ src/api  FastAPI (8521) ── src/services ── src/repositories│
                                  │              │                 │                  │      │
                                  │         src/cerveau ── claude -p (Haiku, Sonnet)   ▼      │
                                  │              │                           db/jarvis.db │
                                  │              ▼                                  (SQLite)  │
                                  │   Obsidian (Markdown)     Radicale (5232) ◀── services/agenda
 Rappels / Calendrier iPhone ◀────┼──────── CalDAV ─────────────┘                           │
                                  └──────────────────────────────────────────────────────────┘
```

## Dossiers

| Dossier | Contenu |
|---|---|
| `web/` | Interface Next.js : `app/` (une page par dossier), `components/` (vues, une par page + éléments partagés), `lib/` (types, client d'API, dates), `e2e/` (Playwright) |
| `web/app/api/jarvis/[...chemin]` | Relais : le navigateur ne connaît jamais le jeton, le serveur Next.js l'ajoute |
| `src/api/` | Routes FastAPI : `main.py` (jeton, tâches de fond), `jarvis.py` (`/api/v1/*`, conventions en tête, assemble `routes/<domaine>.py` ; horloge et aides : `routes/commun.py`), `cerveau.py` (`/api/v1/cerveau/*`) |
| `src/services/` | Règles métier, une par domaine (journal, objectifs, agenda, planificateur, ecole, budget…) ; ouvre `db_session()` |
| `src/repositories/` | SQL pur pour les domaines les plus gros (journal, objectifs, pilote, projets) |
| `src/cerveau/` | Tout ce qui parle à Claude : tri de la note (`analyse`), questions (`question`), actions du chat (`discussion`), résumé de semaine (`resume`), appel de la CLI (`ia`) |
| `src/jarvis/` | Compagnon sans IA : relances et ordres de navigation |
| `src/config.py` | Secrets et réglages (`get_secret`) : environnement puis `~/.config/jarvis/secrets.env` |
| `src/database/connection.py` | Connexion, `init_db()`, migrations |
| `db/` | `schema.sql`, `donnees_initiales.sql`, `migrations/` ; la base `jarvis.db` (ignorée par git) |
| `scripts/` | Lanceur, sauvegarde, timer systemd de sauvegarde |

## Cours (index des savoirs)

Page `/cours` (grande carte de la vue du bas) ; côté API et base, le domaine s'appelle « savoirs ».

`src/services/savoirs.py` lit, **sans jamais y écrire**, les dossiers de `JARVIS_SAVOIRS_DOSSIERS` (séparés par « : »). Chaque fichier utile (les dossiers techniques comme `node_modules`, `.git`, `Library` d'Unity sont sautés) est noté dans `savoirs_fichiers` : chemin, période et matière déduites des dossiers (`UTC/GI03/AI38` → GI03, AI38 ; `PT/Maths` → PT, Maths), type, taille, date et texte extrait. Le texte vient de `pdftotext` pour les PDF (paquet `poppler-utils`, 40 pages au plus), du XML pour les .docx/.pptx/.xlsx/.odt/.odp/.ods, et du fichier lui-même pour le texte et le code ; la recherche passe par SQLite FTS5. L'index se met à jour seul chaque nuit (entre 3 h et 7 h, lanceur seulement), ou par le bouton « Actualiser » : seuls les fichiers nouveaux ou modifiés sont relus. Un disque débranché garde ses fichiers dans l'index ; un dossier retiré des réglages les perd.

**Galaxie** (`/cours?vue=galaxie`, `GET /api/v1/savoirs/galaxie`) : `construire_galaxie` (fonction pure) tire de l'index les périodes, les matières (les fichiers posés à la racine d'une période n'en ont pas), leurs 15 fichiers les plus récents et leurs notions : 4 mots propres (fréquents dans la matière, rares ailleurs) et jusqu'à 4 mots communs à quelques matières, tirés du nom et des 4 000 premiers caractères de chaque fichier, hors code. Le résultat est gardé en mémoire tant que l'index ne change pas (quelques secondes de calcul sur le serveur). `web/components/GalaxieVue.tsx` le dessine sur un canvas (moteur repris de second-brain, voir `NOTICE`).

Le fichier est servi en flux par `GET /api/v1/savoirs/fichiers/{id}/contenu`, après vérification qu'il est toujours à l'intérieur de sa racine. Seuls les PDF, les images et le texte (en `text/plain`) s'ouvrent dans le navigateur ; le reste est téléchargé. « Demande à Jarvis » reçoit les meilleurs extraits (`<fichiers_de_cours>`).

## Couches

```
 web (rendu) ──HTTP──▶ src/api (routes, validation pydantic) ──▶ src/services (règles) ──▶ src/repositories (SQL) ──▶ SQLite
```

- Une route ne contient pas de SQL ; un service ne connaît pas HTTP ; un repository reçoit `conn` en premier argument et ne fait jamais `commit`.
- `src/cerveau/regles.py` (règles), `src/services/tendances.py` et `habitudes.py` (statistiques), `veille.py` (notifications) : aucun appel à Claude, voir `docs/habitudes.md`.
- Les calculs purs (dates, planificateur, normalisation) sont des fonctions séparées, testées sans base.
- Les appels à Claude passent tous par `src/cerveau/ia.py` (`claude -p`, sortie JSON validée par un schéma) ; `JARVIS_IA=0` les coupe (tests, CI).
- La météo (`src/services/meteo.py`, `GET /api/v1/meteo`) vient d'Open-Meteo pour les villes de `METEO_VILLES` ; seules leurs coordonnées sortent du PC. Gardée 30 min en mémoire, lue par le navigateur après l'affichage de l'accueil ; sans réglage ou sans réseau, elle disparaît. Les tests ne l'appellent jamais.
- La dictée vocale (`src/services/dictee.py`, `POST /api/v1/dictee`) transcrit l'audio avec Whisper (`faster-whisper`, modèle `base`, réglage `DICTEE_MODELE`) **sur le PC** : gratuit, hors ligne. Le modèle est téléchargé et chargé à la première dictée (jamais à l'ouverture de l'app), calcule sur un seul cœur (`DICTEE_COEURS`), une dictée à la fois, et quitte la mémoire après 5 minutes sans dictée (`DICTEE_LIBERER_APRES`, `0` = jamais). Avec `DICTEE_DISTANT`, l'audio part d'abord vers un PC plus puissant qui fait tourner `src/api/dictee_distante.py` (`POST /transcrire`, jeton `DICTEE_JETON`, voir `docs/installation.md`) ; s'il est éteint ou en erreur, la dictée se fait sur place. L'audio est gardé 30 jours dans `dictees/` à côté de la base, avec son texte. Avec `?note=AAAA-MM-JJ`, le texte est ajouté à la note du jour côté serveur, même si le navigateur a abandonné. `JARVIS_DICTEE=0` la coupe (tests, e2e) et cache le bouton micro.

## Base de données

SQLite, un seul fichier (`db/jarvis.db`, ou `JARVIS_DB`). Les tables principales :

| Domaine | Tables |
|---|---|
| Journal et corps | `journal_quotidien`, `journal_seances`, `suivis` et `suivi_valeurs` (champs créés par Tim, `src/services/suivis.py`), `sante_jours` et `sante_journal` (export de l'app Santé, `docs/sante.md`), `focus_sessions`, `minuteur_etat` |
| Objectifs, tâches, plan | `objectifs`, `taches`, `plan_creneaux` |
| Note du jour (cerveau) | `notes_jour`, `note_blocs`, `propositions`, `actions`, `resumes_semaine` |
| Automatisations | `routines`, `demandes` (`src/services/routines.py`, `apprentissage.py`) |
| Ce que Jarvis sait | `faits`, `methodes` (`apprentissage.py`), `regles_valeurs`, `regles_proposees` (`docs/habitudes.md`) |
| Agenda (Radicale) | `rendez_vous`, `agenda_rendez_vous`, `agenda_taches` |
| École | `cours_ecole`, `revisions_taches`, `revisions_faites` |
| Savoirs (index des fichiers de cours) | `savoirs_fichiers`, `savoirs_racines`, recherche FTS5 `savoirs_recherche` |
| Projets, Pilote, Finances | `projets`, `projet_*`, `pilote_*`, `budget_*`, `banque_*` (Enable Banking, `docs/banque.md`), `epargne_*` (livrets, projets ; plan par règles : `src/services/plan_epargne.py`), `comptes`, `soldes_comptes` |
| Héritées de DynaStasis (lignes gardées, plus lues) | `semaines_audit`, `score_config`, `modes_config`, `logos_gpa` |

La liste exacte est `db/schema.sql`.

## Migrations

- **Base neuve** : `init_db()` exécute `schema.sql` puis `donnees_initiales.sql`, et fixe `PRAGMA user_version` au numéro de la dernière migration.
- **Base existante** : seules les migrations `db/migrations/NNN_*.sql` de numéro supérieur à `user_version` s'appliquent, chacune dans sa transaction. Les migrations 001 à 033 ont été fusionnées dans `schema.sql` : une base doit être au moins en version 33.
- **Changer le schéma** : ajouter `NNN_description.sql` (numéro suivant) **et** reporter le changement dans `schema.sql`. `tests/test_migrations.py` vérifie qu'une base migrée depuis la version 33 a exactement la même structure qu'une base neuve.
- Avant d'appliquer une migration à la vraie base : `scripts/jarvis-launch.sh stop`, `python3 scripts/backup_db.py`, `env/bin/python main.py init-db`, puis relancer. Le lanceur n'applique pas les migrations.

## Données personnelles

Uniquement dans `db/jarvis.db`, `~/.config/jarvis/secrets.env`, `web/.env.local`, `data/` et le dossier Obsidian, tous hors dépôt.

## Journal des logs

Quand quelque chose cloche, Jarvis le note dans `~/.local/state/jarvis/jarvis.log` (`src/core/logs.py` ; fichier tournant de 1 Mo × 5 ; `JARVIS_LOG_FILE` pour un autre chemin). On y trouve seulement :

- le démarrage et l'arrêt de l'API, avec la version de la base (et un démarrage refusé si la base n'est pas à jour) ;
- chaque requête de l'API en erreur (méthode, chemin sans paramètres, statut, durée ; la trace complète pour une erreur 500), et chaque requête de plus d'1 s, sauf la dictée et les appels à Claude, lents par nature ;
- les messages des services (agenda, révisions, résumé, dictée…), écrits sous leur nom de module `src.…` ;
- les erreurs du relais Next.js et des pages quand l'API ne répond pas ;
- les erreurs JavaScript non gérées du navigateur (message, fichier, ligne, page ; 30 par minute au plus).

Jamais de données saisies (pas le texte des notes, pas les montants), ni les clics. L'onglet **Logs** de Système (`/systeme?vue=logs`) affiche les 200 dernières entrées avec un filtre par niveau ; **Copier** met les lignes dans le presse-papiers pour les coller à Claude. Les sorties brutes des serveurs restent dans `api.log` et `web.log`, à côté.

Si l'API n'est pas encore prête (démarrage, migrations), les pages affichent « Jarvis démarre… » et réessaient toutes les 2 s.

