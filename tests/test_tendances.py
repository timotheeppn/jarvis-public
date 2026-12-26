"""Tendances (src/services/tendances.py) et habitudes (src/services/habitudes.py)."""

from __future__ import annotations

import datetime as dt

import pytest

from src.cerveau import discussion, regles
from src.repositories import objectifs
from src.services import accueil, habitudes, tendances, veille

JEUDI = dt.date(2026, 3, 12)
DIMANCHE = dt.date(2026, 3, 15)


def _chrono(conn, date, heure, minutes):
    conn.execute(
        "INSERT INTO focus_sessions (date_session, heure_debut, duree_min, domaine, source) "
        "VALUES (?, ?, ?, 'ecole', 'manual')",
        (date, heure, minutes),
    )


def _sessions(conn, debut, fin, tenues, total, chrono=None):
    """`total` sessions du plan, une par jour avant JEUDI, dont `tenues` avec un chrono."""
    for i in range(total):
        jour = (JEUDI - dt.timedelta(days=i + 1)).isoformat()
        conn.execute(
            "INSERT INTO plan_creneaux (tache_id, date, debut, fin, titre) VALUES (0, ?, ?, ?, 'T')",
            (jour, debut, fin),
        )
        conn.execute("INSERT OR IGNORE INTO notes_jour (date_note, texte) VALUES (?, 'x')", (jour,))
        if i < tenues:
            _chrono(conn, jour, debut, chrono or 60)


def test_constats_sur_les_semaines_entieres():
    def semaines(*faits):
        return [{"revision": (f, 420)} for f in faits]

    assert tendances.constats(semaines(400, 200)) == []  # trop peu de semaines
    baisse = tendances.constats(semaines(480, 300, 120))
    assert baisse == [
        "Concentration sur les cours en baisse deux semaines de suite : 8 h → 5 h → 2 h."
    ]
    assert "en hausse" in tendances.constats(semaines(60, 120, 300))[0]
    assert tendances.constats(semaines(300, 310, 290, 300)) == [
        "Concentration sur les cours sous la cible 4 semaines sur 4."
    ]
    assert tendances.constats(semaines(430, 440, 450)) == []


def test_une_seule_correction_la_pire():
    bilan = {"revision": (300, 420), "seances": (0, 5), "pilotest": (2, 2)}
    assert "le sport" in tendances.correction(bilan)
    assert "1 h 15 par jour" in tendances.correction({"revision": (100, 420)})
    assert tendances.correction({"pilotest": (2, 2)}) is None


def test_une_semaine_vide_ne_compte_pas(conn):
    _chrono(conn, "2026-03-10", "14:00", 60)
    a = tendances.analyse(conn, JEUDI)
    assert [s["vide"] for s in a["semaines"]] == [True] * 4 + [False]
    assert a["constats"] == [] and a["correction"] is None


def test_analyse_du_dimanche(conn):
    _chrono(conn, "2026-03-10", "14:00", 60)
    dimanche = dt.datetime.combine(DIMANCHE, dt.time(17, 5))
    conn.execute("INSERT INTO notes_jour (date_note, texte) VALUES ('2026-03-15', 'x')")
    assert "analyse" not in veille.a_dire(conn, dimanche.replace(hour=16))
    titre, texte = veille.a_dire(conn, dimanche)["analyse"]
    assert titre.startswith("Ta semaine : 0 cible sur") and len(titre) <= 45
    assert "À corriger d'abord" in texte


def test_sessions_tenues_chrono_ou_tache_cochee(conn):
    _sessions(conn, "14:00", "15:00", 2, 3)
    conn.execute(
        "INSERT INTO taches (id, titre, statut, completed_at) VALUES (77, 'T', 'fait', '2026-03-09 12:00:00')"
    )
    conn.execute("UPDATE plan_creneaux SET tache_id = 77 WHERE date = '2026-03-09'")
    # Un jour où rien n'est noté ne dit rien
    conn.execute(
        "INSERT INTO plan_creneaux (tache_id, date, debut, fin, titre) "
        "VALUES (0, '2026-03-01', '14:00', '15:00', 'T')"
    )
    assert habitudes.sessions_tenues(conn, JEUDI)["apres_midi"] == (3, 3)


def test_les_moments_bien_tenus_sont_remplis_d_abord():
    trous = [(8 * 60, 12 * 60), (13 * 60, 19 * 60), (20 * 60, 22 * 60)]
    comptes = {"matin": (1, 10), "apres_midi": (9, 10), "soir": (0, 2)}
    assert [habitudes.moment(a) for a, _ in habitudes.trier_trous(trous, comptes)] == [
        "apres_midi",
        "soir",  # pas assez d'observations : entre les deux
        "matin",
    ]
    assert habitudes.trier_trous(trous, {"matin": (1, 10), "apres_midi": (1, 2)}) == trous


def test_regle_proposee_puis_acceptee_ou_refusee(conn):
    assert habitudes.proposer(conn, JEUDI) == 0
    _sessions(conn, "09:00", "10:00", 1, 10, 100)
    _sessions(conn, "14:00", "15:00", 9, 10, 100)
    assert habitudes.proposer(conn, JEUDI) == 1
    assert habitudes.proposer(conn, JEUDI) == 0  # une seule fois
    [p] = habitudes.proposees(conn)
    assert p["regle"] == "Pas de session de travail avant 12:00"
    assert p["raison"].startswith("Le matin, tu tiens 1 session sur 10.")
    assert regles.reglage(conn, "debut_plan") == "08:00"  # rien ne change sans accord
    assert "regle" in veille.a_dire(conn, dt.datetime(2026, 3, 12, 13, 0))

    action = {"type": "gerer_regle", "id": p["id"], "valeur": "accepter"}
    assert "Règle acceptée" in "\n".join(
        discussion.executer(conn, [action], JEUDI, dt.datetime(2026, 3, 12, 13, 0), lambda d: [])
    )
    assert regles.reglage(conn, "debut_plan") == "12:00"
    assert habitudes.proposees(conn) == []
    with pytest.raises(habitudes.PropositionIntrouvable):
        habitudes.decider(conn, p["id"], False)


def test_refusee_elle_ne_revient_pas(conn):
    _sessions(conn, "09:00", "10:00", 1, 10, 100)
    _sessions(conn, "14:00", "15:00", 9, 10, 100)
    habitudes.proposer(conn, JEUDI)
    habitudes.decider(conn, habitudes.proposees(conn)[0]["id"], False)
    assert habitudes.proposer(conn, JEUDI + dt.timedelta(days=1)) == 0
    assert regles.reglage(conn, "debut_plan") == "08:00"


def test_sessions_plus_courtes_si_le_chrono_s_arrete_avant(conn):
    for i in range(8):
        _chrono(conn, (JEUDI - dt.timedelta(days=i)).isoformat(), "14:00", 40)
    habitudes.proposer(conn, JEUDI)
    assert habitudes.proposees(conn)[0]["regle"] == "Session de travail de 45 min au plus"


def test_le_plan_ne_peut_pas_finir_avant_de_commencer(conn):
    with pytest.raises(regles.ReglageInvalide):
        regles.regler(conn, "fin_plan", "7h")


def test_les_seances_ratees_ressortent_dans_le_bilan_pas_dans_les_alertes(conn, db):
    for i, (uv, statut) in enumerate([("MA10", "annule"), ("MA10", "annule"), ("PH10", "fait")]):
        tid = conn.execute(
            "INSERT INTO taches (titre, statut, date_echeance) VALUES ('T', ?, '2026-03-10')",
            (statut,),
        ).lastrowid
        conn.execute(
            "INSERT INTO revisions_taches (plan, element, tache_id, jour, uv, minutes) "
            "VALUES ('p', ?, ?, '2026-03-10', ?, 60)",
            (str(i), tid, uv),
        )
    [phrase] = tendances.analyse(conn, JEUDI)["constats"]
    assert phrase == (
        "Révisions des 7 derniers jours : 1 séance sur 3. Surtout manquées : MA10 (2)."
    )
    # Encore ouverte, elle n'est ni « à rendre » ni « en retard »
    conn.execute("UPDATE taches SET statut = 'todo', priorite = 1")
    conn.execute(
        "INSERT INTO taches (titre, genre, date_echeance) VALUES ('Rapport', 'devoir', '2026-03-10')"
    )
    importantes = [t["titre"] for t in objectifs.taches_libres(conn) if t["important"]]
    assert importantes == ["Rapport"]
    conn.commit()
    assert [d["titre"] for d in accueil.cartes(JEUDI)["devoirs"]] == ["Rapport"]
