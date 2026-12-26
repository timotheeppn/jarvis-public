"""Règles de Jarvis (src/cerveau/regles.py) : le cas réel de la note de minuit (« cours de AI05 de 8
à 11h puis kiné à 11h », oublié par le plan du jour), et chaque règle seule."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.cerveau import analyse, discussion, ia, regles, service
from src.database.connection import db_session
from src.services import journee
from src.services import planificateur as pl

VENDREDI = dt.date(2026, 12, 11)
MINUIT = dt.datetime(2026, 12, 11, 0, 20)
PHRASE = "Demain j'ai cours de AI05 de 8 à 11h puis kiné à 11h"


# ─── R-CRENEAU et R-ENCHAINEMENT ──────────────────────────────────────────────


@pytest.mark.parametrize(
    ("ligne", "attendu"),
    [
        (
            "j'ai cours de AI05 de 8 à 11h puis kiné à 11h",
            [("Cours AI05", "08:00", "11:00"), ("Kiné", "11:00", None)],
        ),
        ("kiné de 11 à 12h", [("Kiné", "11:00", "12:00")]),
        ("médecin à 9h30", [("Médecin", "09:30", None)]),
        (
            "TD MT90 14h-16h et réunion projet à 17h",
            [("TD MT90", "14:00", "16:00"), ("Réunion projet", "17:00", None)],
        ),
    ],
)
def test_une_ligne_de_creneaux_donne_un_rendez_vous_par_creneau(ligne, attendu):
    assert [(c.titre, c.heure, c.heure_fin) for c in regles.creneaux(ligne)] == attendu


@pytest.mark.parametrize(
    "ligne",
    [
        "kiné à 11h, j'ai bien dormi",  # ligne mêlée : pour Claude
        "j'ai appris le cours de 8 chapitres",  # pas d'heure
        "appeler le garage à 14h",  # pas un rendez-vous connu
        "cours de 11h à 8h",  # fin avant le début
    ],
)
def test_une_ligne_melee_ou_sans_creneau_reste_pour_claude(ligne):
    assert regles.creneaux(ligne) is None


def test_la_phrase_de_la_note_donne_deux_rendez_vous_sans_ia():
    (bloc,) = analyse.analyser(PHRASE, VENDREDI - dt.timedelta(days=1))
    assert [(p.type, p.titre, p.echeance, p.heure, p.heure_fin) for p in bloc.propositions] == [
        ("rdv", "Cours AI05", "2026-12-11", "08:00", "11:00"),
        ("rdv", "Kiné", "2026-12-11", "11:00", None),
    ]
    assert not bloc.en_attente  # rien à demander à Claude


# ─── R-NUIT ───────────────────────────────────────────────────────────────────


def test_la_nuit_demain_est_le_jour_qui_commence():
    assert regles.references(VENDREDI, MINUIT) == (VENDREDI - dt.timedelta(days=1), VENDREDI)
    assert regles.references(VENDREDI, MINUIT.replace(hour=9)) == (VENDREDI, VENDREDI)
    assert regles.references(VENDREDI, None) == (VENDREDI, VENDREDI)
    # une note datée d'un autre jour que celui de l'écriture : pas de décalage
    assert regles.references(VENDREDI, MINUIT - dt.timedelta(days=1)) == (VENDREDI, VENDREDI)


def _rdv_proposes(conn, jour):
    return [
        (p["titre"], p["echeance"], p["heure"])
        for p in service.etat_jour(conn, jour)["propositions"]
        if p["type"] == "rdv"
    ]


def test_note_de_minuit_avec_demain_tombe_le_jour_qui_commence(db):
    with db_session() as conn:
        service.ajouter(conn, "2026-12-11", PHRASE, maintenant=MINUIT)
        assert _rdv_proposes(conn, "2026-12-11") == [
            ("Cours AI05", "2026-12-11", "08:00"),
            ("Kiné", "2026-12-11", "11:00"),
        ]


def test_note_de_minuit_sans_date_est_pour_le_jour_qui_commence(db):
    with db_session() as conn:
        service.ajouter(conn, "2026-12-11", "cours AI05 de 8h à 11h", maintenant=MINUIT)
        assert _rdv_proposes(conn, "2026-12-11") == [("Cours AI05", "2026-12-11", "08:00")]


def test_de_jour_demain_reste_le_lendemain(db):
    with db_session() as conn:
        service.ajouter(conn, "2026-12-11", PHRASE, maintenant=MINUIT.replace(hour=18))
        assert {e for _, e, _ in _rdv_proposes(conn, "2026-12-11")} == {"2026-12-12"}


# ─── Après Claude : R-SEANCE-A-VENIR, R-TACHE-A-HEURE ─────────────────────────


def test_corriger_une_seance_a_venir_ou_une_tache_a_heure_en_rendez_vous():
    seance = {"type": "seance", "titre": "Kiné", "heure": "11:00", "echeance": "2026-12-11"}
    assert regles.corriger(seance, VENDREDI)["type"] == "rdv"
    demain = {"type": "seance", "titre": "Kiné", "heure": None, "echeance": "2026-12-12"}
    assert regles.corriger(demain, VENDREDI)["type"] == "rdv"
    tache = {"type": "tache", "titre": "Cours AI05", "heure": "08:00", "genre": "devoir"}
    assert regles.corriger(tache, VENDREDI) == {
        **tache,
        "type": "rdv",
        "fait": False,
        "genre": None,
    }
    # une séance faite (sans heure, le jour même) et une tâche sans heure ne changent pas
    faite = {"type": "seance", "titre": "Kiné", "heure": None, "echeance": "2026-12-11"}
    assert regles.corriger(faite, VENDREDI) is faite
    libre = {"type": "tache", "titre": "Réviser", "heure": None}
    assert regles.corriger(libre, VENDREDI) is libre


def test_claude_recoit_les_regles_et_ses_erreurs_sont_corrigees(monkeypatch):
    assert "Un créneau à heure fixe est un rendez-vous" in ia.CONSIGNE
    messages = []

    def lancer(texte):
        messages.append(texte)
        return {
            "blocs": [
                {
                    "id": 1,
                    "propositions": [
                        {
                            "type": "tache",
                            "titre": "Cours AI05",
                            "heure": "08:00",
                            "heure_fin": "11:00",
                        },
                        {"type": "seance", "titre": "Kiné", "heure": "11:00", "categorie": "Kiné"},
                    ],
                }
            ]
        }

    monkeypatch.setattr(ia, "lancer", lancer)
    blocs = [{"id": 1, "texte": "AI05 puis kiné", "compris": [], "ecrit": MINUIT}]
    (cours, kine) = ia.trier(VENDREDI, blocs, {})[1]
    assert (cours["type"], cours["heure"], cours["heure_fin"]) == ("rdv", "08:00", "11:00")
    assert (kine["type"], kine["heure"], kine["echeance"]) == ("rdv", "11:00", "2026-12-11")
    # R-NUIT dite à Claude pour ce bloc
    assert "écrit à 00:20, la nuit : « demain » = vendredi 2026-12-11" in messages[0]


# ─── Planning : R-TRAJET et R-CONFLIT ─────────────────────────────────────────


def test_trajet_autour_des_rendez_vous_a_l_exterieur():
    assert regles.marge("Kiné") == regles.marge("RDV médecin") == regles.TRAJET_MIN
    assert regles.marge("Cours AI05") == regles.marge(None) == 0


def _plan(jour="2026-12-11"):
    with db_session() as conn:
        return [
            (r["debut"], r["fin"], r["titre"])
            for r in conn.execute(
                "SELECT debut, fin, titre FROM plan_creneaux WHERE date = ? AND statut = 'prevu' "
                "ORDER BY debut",
                (jour,),
            )
        ]


@pytest.fixture
def journee_planifiee(db, monkeypatch):
    """Vendredi planifié à 6 h sans rien connaître des cours : des sessions dès 8 h."""
    monkeypatch.setattr(journee, "evenements_du_jour", lambda jour: ([], None))
    with db_session() as conn:
        for titre in ("AI03 · Fiche (1 h 30)", "LH16 · anglais (15 min)", "Trier les logs"):
            conn.execute(
                "INSERT INTO taches (titre, date_echeance) VALUES (?, '2026-12-11')", (titre,)
            )
    journee.planifier_si_besoin(dt.datetime(2026, 12, 11, 6, 3))
    assert _plan()[0][0] == "08:00"


def test_un_rendez_vous_ajoute_apres_le_plan_le_fait_refaire(journee_planifiee):
    avant = _plan()
    with db_session() as conn:  # rien ne chevauche encore : le plan reste
        assert not pl.en_conflit(conn, VENDREDI, dt.datetime(2026, 12, 11, 7), [])
    assert journee.replanifier_si_conflit(VENDREDI, dt.datetime(2026, 12, 11, 7)) is None
    assert _plan() == avant
    with db_session() as conn:
        conn.execute(
            "INSERT INTO rendez_vous (titre, date, heure_debut, heure_fin) "
            "VALUES ('Cours AI05', '2026-12-11', '08:00', '11:00'), "
            "('Kiné', '2026-12-11', '11:00', NULL)"
        )
    assert journee.replanifier_si_conflit(VENDREDI, dt.datetime(2026, 12, 11, 7))
    for debut, fin, _ in _plan():
        # ni pendant le cours, ni pendant le kiné (1 h par défaut) et son trajet (20 min)
        assert fin <= "07:50" or debut >= "12:30", (debut, fin)


def test_un_jour_passe_ou_sans_plan_n_est_pas_refait(db, monkeypatch):
    monkeypatch.setattr(journee, "evenements_du_jour", lambda jour: ([], None))
    assert journee.replanifier_si_conflit(VENDREDI, dt.datetime(2026, 12, 11, 7)) is None
    assert journee.replanifier_si_conflit(VENDREDI, dt.datetime(2026, 12, 12, 7)) is None


def test_valider_le_rendez_vous_de_la_note_refait_le_plan(journee_planifiee, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr("src.api.cerveau.now_local", lambda: dt.datetime(2026, 12, 11, 7))
    with db_session() as conn:
        service.ajouter(conn, "2026-12-11", "cours AI05 de 8h à 11h", maintenant=MINUIT)
        (p,) = [x for x in service.etat_jour(conn, "2026-12-11")["propositions"]]
    client = TestClient(app)
    r = client.post(
        f"/api/v1/cerveau/propositions/{p['id']}/valider",
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    assert all(fin <= "07:50" or debut >= "11:10" for debut, fin, _ in _plan())


# ─── Règles que Tim change ────────────────────────────────────────────────────


def test_regler_une_heure_puis_revenir_au_defaut(conn):
    assert regles.regler(conn, "debut_plan", "12h") == ("12:00", True)
    assert regles.regler(conn, "debut_plan", "12:00") == ("12:00", False)
    assert regles.reglage(conn, "debut_plan") == "12:00"
    assert regles.regler(conn, "debut_plan", "") == ("08:00", True)
    for cle, valeur in (("debut_plan", "bientôt"), ("debut_plan", "25:00"), ("inconnue", "1")):
        with pytest.raises(regles.ReglageInvalide):
            regles.regler(conn, cle, valeur)


def test_changer_une_regle_depuis_la_discussion(conn):
    midi = dt.datetime(2026, 3, 8, 12, 0)

    def dire(cle, valeur):
        a = {"type": "changer_regle", "titre": cle, "valeur": valeur}
        return discussion.executer(conn, [a], midi.date(), midi, lambda d: [])

    assert dire("debut_plan", "12:00") == [
        "✓ Règle changée : pas de session de travail avant 12:00."
    ]
    assert dire("debut_plan", "12:00") == []
    assert dire("debut_plan", "tard")[0].startswith("✗ Règle : Heure attendue")
