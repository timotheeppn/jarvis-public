-- Schéma de la base de Jarvis (SQLite), tel qu'après la migration 034.
--
-- Source de vérité pour une base NEUVE :  l'exécute en entier puis fixe
-- PRAGMA user_version au numéro de la dernière migration. Une base existante n'exécute que les
-- migrations de db/migrations/ dont le numéro dépasse son user_version.
--
-- Pour changer le schéma : ajouter une migration NNN_nom.sql (ou .py) ET reporter le changement
-- ici, pour qu'une base neuve et une base migrée restent identiques (tests/test_migrations.py).
--
-- Tables héritées de DynaStasis gardées parce qu'elles contiennent des lignes, mais plus lues
-- par le code : semaines_audit, score_config, modes_config, logos_gpa.


CREATE TABLE focus_sessions (
    id                  INTEGER PRIMARY KEY,
    numero_session      INTEGER UNIQUE,
    date_session        TEXT    NOT NULL,
    heure_debut         TEXT    NOT NULL,
    heure_fin           TEXT,
    duree_min           REAL,
    heures_manuelles    REAL,
    channel             TEXT    DEFAULT 'local',
    piliers             TEXT,   -- pilier(s) taggés, CSV parmi FORGE/LOGOS/VIGUEUR/RESONNANCE/SYSTEME
    source              TEXT    NOT NULL DEFAULT 'local'
                         CHECK (source IN ('discord_wrk','local_cli','manual')),
    semaine_id          INTEGER REFERENCES semaines_audit(id),
    created_at          TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')), domaine TEXT, objectif_id INTEGER REFERENCES objectifs(id), debut_ts TEXT,
    UNIQUE (date_session, heure_debut, source)
);
CREATE INDEX idx_focus_date ON focus_sessions(date_session DESC);

CREATE TABLE comptes (
    id           INTEGER PRIMARY KEY,
    source       TEXT NOT NULL,
    type_compte  TEXT NOT NULL,
    libelle      TEXT NOT NULL,
    classe_actif TEXT NOT NULL
                  CHECK (classe_actif IN ('liquidites','livrets','actions','fonds_euros','immobilier')),
    actif        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE soldes_comptes (
    id            INTEGER PRIMARY KEY,
    compte_id     INTEGER NOT NULL REFERENCES comptes(id),
    date_snapshot TEXT    NOT NULL,
    solde         REAL    NOT NULL,
    semaine_id    INTEGER REFERENCES semaines_audit(id),
    UNIQUE (compte_id, date_snapshot)
);

CREATE TABLE objectifs (
    id                     INTEGER PRIMARY KEY,
    titre                  TEXT    NOT NULL,
    pilier                 TEXT    NOT NULL
                            CHECK (pilier IN ('FORGE','LOGOS','VIGUEUR','RESONNANCE','SYSTEME')),
    statut                 TEXT    NOT NULL DEFAULT 'actif'
                            CHECK (statut IN ('actif','en_pause','termine','abandonne')),
    date_cible             TEXT,
    description            TEXT,
    priorite  INTEGER DEFAULT 1 CHECK (priorite BETWEEN 1 AND 3),
    created_at             TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at             TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
, domaine TEXT, mesure TEXT, cible REAL);

CREATE TABLE taches (
    id            INTEGER PRIMARY KEY,
    titre         TEXT    NOT NULL,
    description   TEXT,
    objectif_id   INTEGER REFERENCES objectifs(id),
    priorite      INTEGER NOT NULL DEFAULT 3 CHECK (priorite BETWEEN 1 AND 3),
    statut        TEXT    NOT NULL DEFAULT 'todo'
                   CHECK (statut IN ('todo','en_cours','fait','annule')),
    date_debut    TEXT,              -- début de la période (ISO date ou datetime)
    date_echeance TEXT,              -- fin / deadline
    heure_debut   TEXT,              -- "HH:MM"
    heure_fin     TEXT,              -- "HH:MM"
    completed_at  TEXT,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
, cours_id INTEGER REFERENCES cours_ecole(id), genre TEXT, note_obtenue TEXT);
CREATE INDEX idx_taches_priorite ON taches(priorite, statut);

CREATE TABLE cours_ecole (
    id            INTEGER PRIMARY KEY,
    semestre      TEXT,              -- NULL = ligne de référentiel (catalogue) ; sinon "A23 (TC01)"
    code          TEXT    NOT NULL,
    intitule      TEXT    NOT NULL,
    type_uv       TEXT,
    credits       INTEGER,
    note          TEXT,              -- note obtenue pour une ligne d'historique
    description   TEXT,
    disponibilite TEXT,              -- "Automne" | "Printemps" | "Automne, Printemps"
    competences   TEXT,              -- codes référentiel C1-1, C5-2, ... séparés par virgule
    en_cours      INTEGER NOT NULL DEFAULT 0,
    valide        INTEGER NOT NULL DEFAULT 0,
    UNIQUE (semestre, code)
);

CREATE TABLE logos_gpa (
    id                INTEGER PRIMARY KEY CHECK (id = 1),
    tc_gpa            REAL,
    tc_uvs            INTEGER,
    branche_gpa       REAL,
    branche_uvs       INTEGER,
    global_gpa        REAL,
    global_uvs        INTEGER,
    cible_gpa         REAL,
    cible_uvs         INTEGER,
    cs_gpa            REAL,
    cs_uvs            INTEGER,
    tm_gpa            REAL,
    tm_uvs            INTEGER,
    tsh_gpa           REAL,
    tsh_uvs           INTEGER,
    semestres_passes  INTEGER,
    updated_at        TEXT
);

CREATE TABLE projets (
    id          INTEGER PRIMARY KEY,
    titre       TEXT    NOT NULL,
    description TEXT,
    statut      TEXT    NOT NULL DEFAULT 'en_cours'
                 CHECK (statut IN ('en_cours','en_pause','termine','abandonne')),
    objectif_id INTEGER REFERENCES objectifs(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE projet_phases (
    id              INTEGER PRIMARY KEY,
    projet_id       INTEGER NOT NULL REFERENCES projets(id) ON DELETE CASCADE,
    ordre           INTEGER NOT NULL DEFAULT 0,
    titre           TEXT    NOT NULL,
    objectif        TEXT,
    prochaine_etape TEXT,
    notes_json      TEXT,   -- [[titre, corps], ...]
    UNIQUE (projet_id, ordre)
);

CREATE TABLE projet_taches (
    id       INTEGER PRIMARY KEY,
    phase_id INTEGER NOT NULL REFERENCES projet_phases(id) ON DELETE CASCADE,
    ordre    INTEGER NOT NULL DEFAULT 0,
    libelle  TEXT    NOT NULL,
    fait     INTEGER NOT NULL DEFAULT 0 CHECK (fait IN (0, 1)),
    done_at  TEXT
);
CREATE INDEX idx_projets_statut ON projets(statut);
CREATE INDEX idx_projet_phases_projet ON projet_phases(projet_id, ordre);
CREATE INDEX idx_projet_taches_phase ON projet_taches(phase_id, fait);

CREATE TABLE score_config (
    cle    TEXT PRIMARY KEY,
    valeur REAL NOT NULL
);

CREATE TABLE modes_config (
    code              TEXT PRIMARY KEY,
    libelle           TEXT NOT NULL,
    focus_jour_min    REAL NOT NULL,
    focus_semaine_min REAL NOT NULL,
    tag_pro           INTEGER NOT NULL DEFAULT 0,
    ordre             INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE "semaines_audit" (
    id                      INTEGER PRIMARY KEY,
    week_start              TEXT    NOT NULL UNIQUE, -- ISO "2026-05-18"
    week_label              TEXT    NOT NULL,        -- "Audit S21 – 18/05/2026"

    -- VIGUEUR / Intervals.icu
    ctl                     REAL,
    atl                     REAL,
    tsb                     REAL,
    tss                     REAL,
    ctl_delta               REAL,
    vo2max                  REAL,
    distance_km             REAL,
    temps_sport_min         REAL,

    -- TEMPS ÉCRAN / Samsung ADB
    screen_time_min         REAL,
    top_apps_text           TEXT,

    -- FINANCE
    capital_eur             REAL,
    investissement_pea      INTEGER DEFAULT 0,
    av_fonds_euros          INTEGER DEFAULT 0,
    av_uc_diversifies       INTEGER DEFAULT 0,

    -- RÉSONNANCE
    social                  TEXT CHECK (social IN ('Connecté/Ressourcé','Isolé',NULL)),
    pivot                   TEXT,

    -- ROLLUPS calculés (cascade depuis focus_sessions + habitude_logs)
    deep_focus_min          REAL,
    nuits_bonne_recup       INTEGER,
    sessions_lecture        INTEGER,
    sessions_sport          INTEGER,
    sessions_jeune          INTEGER,
    score_semaine           REAL,   -- score semaine 0-100 (100=parfait)
    hrv_delta_s1            REAL,   -- delta HRV médiane vs semaine précédente
    focus_engagement_min     REAL,   -- minutes focus taguées FORGE_ENGAGEMENT (rollup cascade)
    focus_projets_fond_min  REAL,   -- minutes focus FORGE_HARDSKILLS+FORGE_PRO+LOGOS (rollup cascade)
    alertes_json            TEXT,

    -- META
    mode_actif              TEXT ,
    created_at              TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at              TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
, is_frozen INTEGER NOT NULL DEFAULT 0);

CREATE TABLE journal_quotidien (
    date_entry      TEXT PRIMARY KEY,          -- AAAA-MM-JJ
    travail_redige  TEXT,                      -- ce que j'ai rédigé / produit aujourd'hui
    notions         TEXT,                      -- notions apprises
    sport_type      TEXT,                      -- ex. muscu haut du corps, course
    sport_min       INTEGER,                   -- durée de la séance (minutes)
    sport_notes     TEXT,                      -- détail de la séance
    focus_min       INTEGER,                   -- temps de concentration (minutes)
    poids_kg        REAL,
    nlh_avancement  TEXT,                      -- avancée sur le projet NLH
    nlh_pct         INTEGER,                   -- avancement global du projet NLH (0-100)
    coucher         TEXT,                      -- HH:MM (veille au soir)
    lever           TEXT,                      -- HH:MM
    sommeil_min     INTEGER,                   -- calculé à partir de coucher / lever
    maj_le          TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
, ecran_min INTEGER, sans_sport INTEGER NOT NULL DEFAULT 0);

CREATE TABLE pilote_programmes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nom          TEXT NOT NULL,
    organisme    TEXT,
    url          TEXT,                         -- accès direct au site du programme
    statut       TEXT NOT NULL DEFAULT 'À surveiller',
    ouverture    TEXT,                         -- AAAA-MM-JJ : ouverture des candidatures
    date_limite  TEXT,                         -- AAAA-MM-JJ : clôture des candidatures
    conditions   TEXT,                         -- âge, diplôme, anglais, médical…
    notes        TEXT,
    maj_le       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
, pays TEXT, financement TEXT, langue TEXT);

CREATE TABLE pilote_etapes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    programme_id  INTEGER REFERENCES pilote_programmes(id) ON DELETE CASCADE,
    titre         TEXT NOT NULL,
    fait          INTEGER NOT NULL DEFAULT 0,
    echeance      TEXT,
    ordre         INTEGER NOT NULL DEFAULT 0,
    notes         TEXT
);
CREATE INDEX idx_pilote_etapes_programme ON pilote_etapes(programme_id);

CREATE TABLE pilote_liens (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    titre      TEXT NOT NULL,
    url        TEXT,
    categorie  TEXT NOT NULL DEFAULT 'Autre',  -- Préparation, Médical, Autre
    notes      TEXT,
    ordre      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE journal_seances (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date_entry  TEXT NOT NULL,
    categorie   TEXT NOT NULL,  -- Salle de musculation, Piste, Vélo, Street workout, Kiné, Autre
    duree_min   INTEGER,
    notes       TEXT
);
CREATE INDEX idx_journal_seances_date ON journal_seances(date_entry);

CREATE TABLE minuteur_etat (
    id                INTEGER PRIMARY KEY CHECK (id = 1),
    phase             TEXT    NOT NULL DEFAULT 'inactif'
                      CHECK (phase IN ('inactif', 'travail', 'pause', 'pret', 'suspendu')),
    phase_suspendue   TEXT    CHECK (phase_suspendue IN ('travail', 'pause')),
    debut_phase       TEXT,                    -- AAAA-MM-JJTHH:MM:SS, heure locale
    duree_phase_s     INTEGER,                 -- durée de la phase en cours
    reste_s           INTEGER,                 -- temps restant quand le minuteur est suspendu
    travail_min       INTEGER NOT NULL DEFAULT 25,
    pause_min         INTEGER NOT NULL DEFAULT 5,
    pause_longue      INTEGER NOT NULL DEFAULT 0,   -- 1 : pause de 15 min toutes les 4 séances
    cycles            INTEGER NOT NULL DEFAULT 0,   -- séances de travail terminées dans la série
    domaine           TEXT,
    objectif_id       INTEGER REFERENCES objectifs(id),
    -- Pause du chrono : temps déjà fait avant la session en cours, et session close par la pause
    chrono_cumul_s    INTEGER NOT NULL DEFAULT 0 CHECK (chrono_cumul_s >= 0),
    chrono_session_id INTEGER REFERENCES focus_sessions(id) ON DELETE SET NULL   -- NULL : pas en pause
);

CREATE TABLE projet_liens (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    projet  TEXT NOT NULL,
    titre   TEXT NOT NULL,
    url     TEXT NOT NULL,                     -- toujours https://
    ordre   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_projet_liens_projet ON projet_liens(projet);

CREATE TABLE projet_notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    projet     TEXT NOT NULL,
    date_note  TEXT NOT NULL,                  -- AAAA-MM-JJ
    texte      TEXT NOT NULL,
    cree_le    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX idx_projet_notes_projet ON projet_notes(projet, date_note);

CREATE TABLE budget_categories (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    nom               TEXT    NOT NULL UNIQUE,
    plafond_centimes  INTEGER NOT NULL DEFAULT 0 CHECK (plafond_centimes >= 0),  -- par mois
    ordre             INTEGER NOT NULL DEFAULT 0,
    actif             INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE budget_depenses (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    date_depense      TEXT    NOT NULL,                                   -- AAAA-MM-JJ
    montant_centimes  INTEGER NOT NULL CHECK (montant_centimes > 0),
    categorie_id      INTEGER NOT NULL REFERENCES budget_categories(id),
    libelle           TEXT,
    cree_le           TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX idx_budget_depenses_date ON budget_depenses(date_depense);

CREATE TABLE budget_mois (
    mois                       TEXT PRIMARY KEY,                          -- AAAA-MM
    revenus_centimes           INTEGER NOT NULL DEFAULT 0 CHECK (revenus_centimes >= 0),
    objectif_epargne_centimes  INTEGER NOT NULL DEFAULT 0 CHECK (objectif_epargne_centimes >= 0)
);

CREATE TABLE projet_todo (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    projet   TEXT    NOT NULL,
    section  TEXT    NOT NULL,
    ordre    INTEGER NOT NULL,
    libelle  TEXT    NOT NULL,
    fait     INTEGER NOT NULL DEFAULT 0,
    UNIQUE (projet, ordre)
);

CREATE TABLE notes_jour (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    date_note TEXT    NOT NULL,                         -- AAAA-MM-JJ (fuseau configuré)
    texte     TEXT    NOT NULL,
    source    TEXT    NOT NULL DEFAULT 'pc'
               CHECK (source IN ('pc', 'telephone', 'tablette')),
    ajoute_le TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX idx_notes_jour_date ON notes_jour(date_note, id);

CREATE TABLE note_blocs (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    date_note TEXT    NOT NULL,
    ordre     INTEGER NOT NULL,
    texte     TEXT    NOT NULL,
    empreinte TEXT    NOT NULL,
    statut    TEXT    NOT NULL DEFAULT 'en_attente'
               CHECK (statut IN ('en_attente', 'traite', 'ignore')),
    cree_le   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')), ia_essais INTEGER NOT NULL DEFAULT 0,
    UNIQUE (date_note, empreinte)
);

CREATE TABLE actions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    proposition_id INTEGER NOT NULL REFERENCES propositions(id),
    genre          TEXT    NOT NULL CHECK (genre IN ('valider', 'refuser')),
    table_cible    TEXT,                                 -- ligne créée par la validation
    ligne_id       INTEGER,
    avant          TEXT    NOT NULL,
    fait_le        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    annulee_le     TEXT
);
CREATE INDEX idx_actions_proposition ON actions(proposition_id);

CREATE TABLE agenda_taches (
    href TEXT PRIMARY KEY,
    uid TEXT NOT NULL,
    tache_id INTEGER NOT NULL UNIQUE REFERENCES taches(id) ON DELETE CASCADE,
    etag TEXT,
    empreinte TEXT NOT NULL
, collection TEXT NOT NULL DEFAULT 'jarvis');

CREATE TABLE revisions_taches (
    plan TEXT NOT NULL,
    element TEXT NOT NULL,
    tache_id INTEGER NOT NULL UNIQUE REFERENCES taches(id) ON DELETE CASCADE,
    jour TEXT,                                         -- AAAA-MM-JJ
    uv TEXT,
    minutes INTEGER,
    PRIMARY KEY (plan, element)
);

-- « J'ai fait 1 h de maths hier » : total du jour pour une UV (src/services/revisions.py)
CREATE TABLE revisions_faites (
    uv      TEXT NOT NULL,
    date    TEXT NOT NULL,                             -- AAAA-MM-JJ
    minutes INTEGER NOT NULL CHECK (minutes > 0),
    PRIMARY KEY (uv, date)
) WITHOUT ROWID;

-- Règles que Tim a changées (REGLAGES de src/cerveau/regles.py) ; absente : valeur par défaut
CREATE TABLE regles_valeurs (
    cle    TEXT PRIMARY KEY,
    valeur TEXT NOT NULL,
    maj_le TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
) WITHOUT ROWID;

-- Règles que Jarvis propose d'après les habitudes (src/services/habitudes.py) : rien ne change sans accord.
CREATE TABLE regles_proposees (
    id      INTEGER PRIMARY KEY,
    cle     TEXT NOT NULL,                             -- REGLAGES de src/cerveau/regles.py
    valeur  TEXT NOT NULL,
    raison  TEXT NOT NULL,
    statut  TEXT NOT NULL DEFAULT 'proposee' CHECK (statut IN ('proposee', 'acceptee', 'refusee')),
    cree_le TEXT NOT NULL,                             -- AAAA-MM-JJ
    UNIQUE (cle, valeur)
);

CREATE TABLE rendez_vous (
    id          INTEGER PRIMARY KEY,
    titre       TEXT NOT NULL,
    date        TEXT NOT NULL,                           -- AAAA-MM-JJ
    heure_debut TEXT,                                    -- HH:MM ; NULL = toute la journée
    heure_fin   TEXT,
    description TEXT,
    cree_le     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE agenda_rendez_vous (
    rdv_id    INTEGER PRIMARY KEY,
    href      TEXT NOT NULL UNIQUE,
    etag      TEXT,
    empreinte TEXT NOT NULL
);

CREATE TABLE "propositions" (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    bloc_id           INTEGER NOT NULL REFERENCES note_blocs(id),
    type              TEXT    NOT NULL
                       CHECK (type IN ('tache', 'rdv', 'decision', 'idee', 'appris', 'seance',
                                       'mesure', 'inconnu')),
    axe               TEXT    CHECK (axe IN ('etudes', 'aviation', 'corps', 'perso')),
    projet            TEXT,
    titre             TEXT    NOT NULL,
    echeance          TEXT,                              -- AAAA-MM-JJ (jour d'une séance ou d'une mesure)
    duree_min         INTEGER,
    priorite          INTEGER CHECK (priorite BETWEEN 1 AND 4),
    fait              INTEGER NOT NULL DEFAULT 0,
    statut            TEXT    NOT NULL DEFAULT 'proposee'
                       CHECK (statut IN ('proposee', 'validee', 'refusee')),
    destination_table TEXT,
    destination_id    INTEGER,
    cree_le           TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    maj_le            TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    genre             TEXT    CHECK (genre IN ('devoir', 'examen')),
    objectif_id       INTEGER REFERENCES objectifs(id),
    heure             TEXT,
    heure_fin         TEXT,
    details           TEXT,                              -- JSON
    origine           TEXT    NOT NULL DEFAULT 'note' CHECK (origine IN ('note', 'claude'))
);
CREATE INDEX idx_propositions_statut ON propositions(statut, id);
CREATE INDEX idx_propositions_bloc ON propositions(bloc_id);

CREATE TABLE plan_creneaux (
    id         INTEGER PRIMARY KEY,
    tache_id   INTEGER NOT NULL,                 -- pas de clé étrangère : la tâche peut disparaître
    date       TEXT    NOT NULL,                 -- AAAA-MM-JJ
    debut      TEXT    NOT NULL,                 -- HH:MM
    fin        TEXT    NOT NULL,                 -- HH:MM
    titre      TEXT    NOT NULL,
    statut     TEXT    NOT NULL DEFAULT 'prevu' CHECK (statut IN ('prevu', 'retire', 'efface')),
    href       TEXT,
    etag       TEXT,
    empreinte  TEXT,
    cree_le    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX idx_plan_creneaux_date ON plan_creneaux(date, statut);

CREATE TABLE resumes_semaine (
    lundi    TEXT PRIMARY KEY,                       -- AAAA-MM-JJ
    texte    TEXT NOT NULL,                          -- Markdown
    cree_le  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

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

-- Savoirs : index des fichiers de cours (lecture seule) et recherche plein texte (FTS5).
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

-- Boîte Gmail (src/services/mails.py) : mails déjà traités, notifications de Jarvis (Scriptable).
CREATE TABLE mails_traites (
    message_id  TEXT PRIMARY KEY,                  -- en-tête Message-ID (ou empreinte du mail)
    traite_le   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE notifications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,                     -- rdv, tache, ecole, github, healthchecks, et veille.py
    titre       TEXT NOT NULL,
    texte       TEXT,
    lien        TEXT,
    rdv_id      INTEGER REFERENCES rendez_vous(id) ON DELETE SET NULL,
    lue         INTEGER NOT NULL DEFAULT 0,
    cree_le     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX idx_notifications_lue ON notifications(lue, id);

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

-- Pochettes de révision (src/services/pochettes.py), page Échanges.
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

-- Banque (Enable Banking, lecture seule) : voir db/migrations/040_banque.sql.
CREATE TABLE banque_connexions (
    id             INTEGER PRIMARY KEY,
    banque         TEXT NOT NULL,
    pays           TEXT NOT NULL,
    etat           TEXT NOT NULL UNIQUE,              -- « state » envoyé à la banque, revient au retour
    session_id     TEXT UNIQUE,                       -- vide tant que la banque n'a pas répondu
    valide_jusqua  TEXT,                              -- fin du consentement (ISO 8601)
    cree_le        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    releve_le      TEXT,                              -- dernière relève réussie
    erreur         TEXT                               -- dernière erreur de relève, en clair
);

CREATE TABLE banque_comptes (
    id              INTEGER PRIMARY KEY,
    cle             TEXT NOT NULL UNIQUE,             -- identification_hash : stable d'une connexion à l'autre
    uid             TEXT NOT NULL,                    -- identifiant du compte dans la connexion en cours
    connexion_id    INTEGER REFERENCES banque_connexions(id) ON DELETE SET NULL,
    nom             TEXT NOT NULL,
    iban_fin        TEXT,                             -- 4 derniers caractères de l'IBAN
    devise          TEXT NOT NULL DEFAULT 'EUR',
    solde_centimes  INTEGER,
    solde_le        TEXT
);

CREATE TABLE banque_transactions (
    id                INTEGER PRIMARY KEY,
    compte_id         INTEGER NOT NULL REFERENCES banque_comptes(id) ON DELETE CASCADE,
    reference         TEXT NOT NULL,                  -- entry_reference de la banque, ou empreinte
    date_operation    TEXT NOT NULL,                  -- AAAA-MM-JJ
    montant_centimes  INTEGER NOT NULL,               -- négatif : débit
    libelle           TEXT NOT NULL,
    marchand          TEXT NOT NULL,                  -- clé de rapprochement (« carrefour »)
    depense_id        INTEGER REFERENCES budget_depenses(id) ON DELETE SET NULL,
    ignoree           INTEGER NOT NULL DEFAULT 0,
    UNIQUE (compte_id, reference)
);
CREATE INDEX idx_banque_transactions_date ON banque_transactions(date_operation);
CREATE INDEX idx_banque_transactions_marchand ON banque_transactions(marchand);

-- Épargne de la page Finances (src/services/epargne.py), en centimes entiers :
-- livrets dont le solde est saisi à la main (la DSP2 n'oblige pas les banques à les partager),
-- projets (permis, voyage…) avec un montant visé, une date et les sommes mises de côté.
CREATE TABLE epargne_livrets (
    id             INTEGER PRIMARY KEY,
    nom            TEXT NOT NULL UNIQUE,
    solde_centimes INTEGER NOT NULL DEFAULT 0,
    maj_le         TEXT NOT NULL                       -- jour de la dernière saisie
);
CREATE TABLE epargne_projets (
    id             INTEGER PRIMARY KEY,
    nom            TEXT NOT NULL,
    cible_centimes INTEGER NOT NULL CHECK (cible_centimes > 0),
    date_cible     TEXT,                               -- AAAA-MM-JJ, facultative
    cree_le        TEXT NOT NULL,
    archive        INTEGER NOT NULL DEFAULT 0,         -- projet fini ou abandonné : caché
    description    TEXT                                -- ce qu'il faut acheter ou prévoir, facultatif
);
CREATE TABLE epargne_mouvements (
    id               INTEGER PRIMARY KEY,
    projet_id        INTEGER NOT NULL REFERENCES epargne_projets(id) ON DELETE CASCADE,
    jour             TEXT NOT NULL,
    montant_centimes INTEGER NOT NULL CHECK (montant_centimes <> 0),  -- négatif : on reprend
    note             TEXT
);
CREATE INDEX idx_epargne_mouvements_projet ON epargne_mouvements(projet_id);

-- Épargne possible (src/services/epargne.py) : le maximum qu'on veut mettre de côté chaque mois
-- pour ses projets. Une seule ligne ; absente ou NULL : tout ce qui reste après les frais fixes.
-- seuil_centimes (src/services/plan_epargne.py) : sous ce montant on ne touche plus aux livrets.
CREATE TABLE epargne_reglages (
    id                    INTEGER PRIMARY KEY CHECK (id = 1),
    max_mensuel_centimes  INTEGER CHECK (max_mensuel_centimes IS NULL OR max_mensuel_centimes >= 0),
    seuil_centimes        INTEGER NOT NULL DEFAULT 100000 CHECK (seuil_centimes >= 0)
);

-- Suivis libres (src/services/suivis.py) : champs créés par Tim en discutant, sans code.
CREATE TABLE suivis (
    id      INTEGER PRIMARY KEY,
    nom     TEXT NOT NULL,
    cle     TEXT NOT NULL UNIQUE,                      -- nom en minuscules sans accents
    genre   TEXT NOT NULL CHECK (genre IN ('nombre', 'duree', 'oui_non', 'texte')),
    unite   TEXT,                                      -- « tasses », « pages » (genre nombre)
    cree_le TEXT NOT NULL,
    archive INTEGER NOT NULL DEFAULT 0                 -- arrêté : caché, valeurs gardées
);
CREATE TABLE suivi_valeurs (
    suivi_id INTEGER NOT NULL REFERENCES suivis(id) ON DELETE CASCADE,
    date     TEXT NOT NULL,                            -- AAAA-MM-JJ
    valeur   REAL,                                     -- nombre, minutes, ou 1 (oui) / 0 (non)
    texte    TEXT,                                     -- genre texte
    PRIMARY KEY (suivi_id, date),
    CHECK ((valeur IS NULL) <> (texte IS NULL))
);
CREATE INDEX idx_suivi_valeurs_date ON suivi_valeurs(date);

-- Page Automatisations : routines planifiées (src/services/routines.py), méthodes apprises et
-- demandes d'évolution (src/services/apprentissage.py).
CREATE TABLE routines (
    id            INTEGER PRIMARY KEY,
    nom           TEXT NOT NULL,
    cle           TEXT NOT NULL UNIQUE,                -- nom en minuscules sans accents
    heure         TEXT NOT NULL,                       -- HH:MM
    jours         TEXT NOT NULL,                       -- « 0 » lundi à « 6 » dimanche, ex. « 06 » ; '' si jour_mois
    jour_mois     INTEGER CHECK (jour_mois BETWEEN 1 AND 31),  -- 31 : dernier jour du mois
    condition     TEXT,                                -- NULL : toujours
    etapes        TEXT NOT NULL,                       -- JSON : [{type, texte, dans_jours}]
    active        INTEGER NOT NULL DEFAULT 1,
    derniere_le   TEXT,                                -- dernier jour traité : une fois par jour
    dernier_compte TEXT,                               -- compte rendu du dernier passage
    cree_le       TEXT NOT NULL
);
CREATE TABLE methodes (
    id      INTEGER PRIMARY KEY,
    titre   TEXT NOT NULL,
    cle     TEXT NOT NULL UNIQUE,
    quand   TEXT NOT NULL,                             -- dans quel cas la suivre
    faire   TEXT NOT NULL,                             -- ce que Jarvis doit faire
    statut  TEXT NOT NULL DEFAULT 'proposee' CHECK (statut IN ('proposee', 'active', 'refusee')),
    cree_le TEXT NOT NULL
);
CREATE TABLE faits (
    id      INTEGER PRIMARY KEY,
    texte   TEXT NOT NULL,                             -- une phrase
    cle     TEXT NOT NULL UNIQUE,                      -- sans accents ni majuscules
    statut  TEXT NOT NULL DEFAULT 'proposee' CHECK (statut IN ('proposee', 'active', 'refusee')),
    cree_le TEXT NOT NULL                              -- AAAA-MM-JJ
);
CREATE TABLE demandes (
    id      INTEGER PRIMARY KEY,
    titre   TEXT NOT NULL,
    cle     TEXT NOT NULL UNIQUE,
    genre   TEXT NOT NULL CHECK (genre IN ('evolution', 'correctif')),
    besoin  TEXT NOT NULL,
    faite   INTEGER NOT NULL DEFAULT 0,
    cree_le TEXT NOT NULL
);
-- Données de l'app Santé de l'iPhone (src/services/sante.py, scripts/import_sante.py).
-- Une valeur par jour et par mesure, calculée à partir de l'export.
CREATE TABLE sante_jours (
    date      TEXT NOT NULL,                           -- AAAA-MM-JJ, heure locale
    mesure    TEXT NOT NULL,                           -- clé de MESURES (src/services/sante.py)
    valeur    REAL NOT NULL,
    unite     TEXT NOT NULL,
    source    TEXT NOT NULL,                           -- « Apple Watch », « iPhone + Apple Watch »…
    export_le INTEGER NOT NULL,                        -- date de l'export (secondes UTC) : un vieux n'écrase pas un récent
    PRIMARY KEY (date, mesure)
) WITHOUT ROWID;
-- Ce que l'import a écrit dans le journal : évite les doublons et permet d'annuler.
CREATE TABLE sante_journal (
    genre      TEXT NOT NULL CHECK (genre IN ('seance', 'poids')),
    debut      INTEGER NOT NULL,                       -- secondes UTC
    fin        INTEGER NOT NULL,
    date_entry TEXT NOT NULL,
    categorie  TEXT,                                   -- séance, telle qu'écrite dans journal_seances
    duree_min  INTEGER,
    notes      TEXT,
    poids_kg   REAL,
    jour_cree  INTEGER NOT NULL DEFAULT 0,             -- 1 : le jour n'existait pas dans le journal
    PRIMARY KEY (genre, debut)
);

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
