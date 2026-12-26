"""Notifications de relance (src/services/veille.py)."""

from __future__ import annotations

import datetime as dt

from src.services import revisions, soiree, tendances, veille

JEUDI = dt.date(2026, 3, 12)
MIDI = dt.datetime(2026, 3, 12, 12, 10)


def _journal(conn, date, **champs):
    cols = ", ".join(["date_entry", *champs])
    conn.execute(
        f"INSERT INTO journal_quotidien ({cols}) VALUES ({', '.join('?' * (len(champs) + 1))})",
        (date, *champs.values()),
    )


def _chrono(conn, date, minutes):
    conn.execute(
        "INSERT INTO focus_sessions (date_session, heure_debut, duree_min, domaine, source) "
        "VALUES (?, '10:00', ?, 'ecole', 'manual')",
        (date, minutes),
    )


def test_silence_compte_les_saisies_pas_les_imports(conn):
    assert veille.jours_de_silence(conn, JEUDI) is None  # jamais rien noté : pas d'alerte
    _journal(conn, "2026-03-08", travail_redige="Rapport")
    # Séance et poids venus de l'app Santé, temps d'écran automatique : pas une saisie
    _journal(conn, "2026-03-11", poids_kg=70, ecran_min=120)
    conn.execute(
        "INSERT INTO journal_seances (date_entry, categorie, duree_min) VALUES ('2026-03-11', 'Vélo', 30)"
    )
    conn.execute(
        "INSERT INTO sante_journal (genre, debut, fin, date_entry, categorie) "
        "VALUES ('seance', 1, 2, '2026-03-11', 'Vélo')"
    )
    assert veille.jours_de_silence(conn, JEUDI) == 4
    messages = veille.a_dire(conn, MIDI)
    assert list(messages) == ["silence"]  # seule : le reste serait faux
    assert "4 jours" in messages["silence"][0]
    conn.execute(
        "INSERT INTO journal_seances (date_entry, categorie) VALUES ('2026-03-11', 'Salle')"
    )
    assert veille.jours_de_silence(conn, JEUDI) == 1


def test_sommeil_pas_saisi(conn):
    _journal(conn, "2026-03-09", sommeil_min=480)
    _journal(conn, "2026-03-11", notions="Graphes")
    assert "3 jours" in veille.a_dire(conn, MIDI)["sommeil"][0]
    assert "sommeil" not in veille.a_dire(conn, MIDI - dt.timedelta(days=1))
    assert "sommeil" not in veille.a_dire(conn, MIDI + dt.timedelta(days=90))


def test_cibles_de_la_semaine():
    bilan = {"revision": (120, 420), "seances": (0, 5), "pilotest": (1, 2)}
    titre, texte = veille.message_semaine(bilan, JEUDI)
    assert titre == "Il te manque 5 h de cours et 5 séances de sport"
    assert texte.startswith("Depuis lundi : 2 h sur 7 h de cours ; 0 séance sur 5 séances de sport")
    assert "dimanche soir" in texte
    assert veille.message_semaine({"revision": (400, 420)}, JEUDI) is None
    assert veille.message_semaine({"revision": (180, 420)}, JEUDI) is None  # dans le rythme


def test_la_cible_de_revision_vient_du_plan(conn, monkeypatch):
    plan = {
        "jours": [
            {
                "date": "2026-03-10",
                "taches": [{"id": "a", "uv": "MA10", "titre": "Fiche", "heures": 3}],
            }
        ]
    }
    monkeypatch.setattr(revisions, "plans", lambda: {"p": plan})
    _chrono(conn, "2026-03-10", 45)
    assert tendances.bilan_semaine(conn, JEUDI)["revision"] == (45, 180)
    revisions.noter(conn, "MA10", dt.date(2026, 3, 10), 90, JEUDI)
    assert tendances.bilan_semaine(conn, JEUDI)["revision"] == (90, 180)


def test_une_notification_par_genre_puis_une_pause(conn):
    _journal(conn, "2026-03-08", travail_redige="Rapport")

    def passer(jours, heure=12):
        m = MIDI.replace(hour=heure) + dt.timedelta(days=jours)
        envoyes = veille.passer(conn, m)
        conn.execute("UPDATE notifications SET cree_le = ? WHERE cree_le > ?", (f"{m}", f"{m}"))
        return envoyes

    assert passer(0, 8) == passer(0, 21) == []  # ni la nuit ni le soir
    assert passer(0) == ["silence"]
    assert passer(0, 15) == passer(1) == passer(2) == []
    assert passer(3) == ["silence"]
    lignes = conn.execute("SELECT lue, lien FROM notifications ORDER BY id").fetchall()
    assert [tuple(r) for r in lignes] == [
        (1, "/note"),
        (0, "/note"),
    ]


def test_rappel_du_soir_change_de_phrase():
    demain = dt.date(2026, 3, 13)
    titre, _ = soiree.contenu(["les notions"], demain, [], "", silence=2)
    assert titre == "Rien noté depuis 2 jours : raconte-moi en une phrase"
    assert soiree.contenu(["les notions"], demain, [], "", silence=1)[0].startswith("Remplis")
    assert soiree.contenu([], demain, [], "", ["MA10 · Fiche"])[1].startswith("Révisions du jour")
