-- Pause du chrono partagée entre les appareils (src/services/concentration.py) : jusqu'ici elle
-- n'existait que dans l'écran qui l'avait demandée. `chrono_session_id` est la session close par la
-- pause (NULL : pas en pause) ; `chrono_cumul_s`, le temps déjà fait avant la session en cours.
ALTER TABLE minuteur_etat ADD COLUMN chrono_cumul_s INTEGER NOT NULL DEFAULT 0
    CHECK (chrono_cumul_s >= 0);
ALTER TABLE minuteur_etat ADD COLUMN chrono_session_id INTEGER
    REFERENCES focus_sessions(id) ON DELETE SET NULL;
