-- Boîte Gmail lue par Jarvis (src/services/mails.py) : mails déjà traités, et notifications
-- de Jarvis (rendez-vous ajoutés depuis un mail, GitHub, healthchecks.io), lues par Scriptable.
CREATE TABLE mails_traites (
    message_id  TEXT PRIMARY KEY,                  -- en-tête Message-ID (ou empreinte du mail)
    traite_le   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE notifications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,                     -- rdv, ecole, github, healthchecks
    titre       TEXT NOT NULL,
    texte       TEXT,
    lien        TEXT,
    rdv_id      INTEGER REFERENCES rendez_vous(id) ON DELETE SET NULL,
    lue         INTEGER NOT NULL DEFAULT 0,
    cree_le     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX idx_notifications_lue ON notifications(lue, id);
