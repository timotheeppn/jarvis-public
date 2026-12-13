-- Ménage de l'héritage DynaStasis (décembre 2026) : vues du score hebdomadaire et tables des
-- anciens modules (séances, charge d'entraînement, Strava, Intervals, temps d'écran Android,
-- audits, notes NPT, finances importées). Toutes étaient vides : aucune donnée n'est perdue.
-- Les tables héritées qui contiennent encore des lignes (semaines_audit, score_config,
-- modes_config, logos_gpa) sont gardées.
DROP VIEW IF EXISTS v_deep_focus_hebdo;
DROP VIEW IF EXISTS v_habitudes_hebdo;
DROP VIEW IF EXISTS v_net_worth_actuel;
DROP VIEW IF EXISTS v_progression_quotidienne;
DROP VIEW IF EXISTS v_score_params;
DROP VIEW IF EXISTS v_score_semaine;
DROP VIEW IF EXISTS v_vigueur_hebdo;

DROP TABLE IF EXISTS workout_session_sets;
DROP TABLE IF EXISTS workout_session_exercises;
DROP TABLE IF EXISTS workout_sessions;
DROP TABLE IF EXISTS workout_template_sets;
DROP TABLE IF EXISTS workout_template_exercises;
DROP TABLE IF EXISTS workout_templates;
DROP TABLE IF EXISTS exercise_library;
DROP TABLE IF EXISTS vigueur_personal_records;
DROP TABLE IF EXISTS vigueur_predictions_logs;
DROP TABLE IF EXISTS vigueur_entries;
DROP TABLE IF EXISTS charge_locale;
DROP TABLE IF EXISTS training_counter;
DROP TABLE IF EXISTS plan_entrainement;
DROP TABLE IF EXISTS intervals_activities;
DROP TABLE IF EXISTS strava_oauth_tokens;
DROP TABLE IF EXISTS screen_sessions;
DROP TABLE IF EXISTS apps_distrayantes;
DROP TABLE IF EXISTS habitude_logs;
DROP TABLE IF EXISTS audit_narrative;
DROP TABLE IF EXISTS audit_trimestriel;
DROP TABLE IF EXISTS audit_annuel;
DROP TABLE IF EXISTS npt_chantier_entrees;
DROP TABLE IF EXISTS npt_chantiers;
DROP TABLE IF EXISTS npt_notes;
DROP TABLE IF EXISTS npt_personnes;
DROP TABLE IF EXISTS documents;
DROP TABLE IF EXISTS profil_contenu;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS positions_investissement;
DROP TABLE IF EXISTS budgets_mensuels;
DROP TABLE IF EXISTS revenus_budget;
DROP TABLE IF EXISTS depenses_budget;
DROP TABLE IF EXISTS sequences_mode;
DROP TABLE IF EXISTS system_freezes;
DROP TABLE IF EXISTS sync_checkpoints;
DROP TABLE IF EXISTS logs_systeme;
