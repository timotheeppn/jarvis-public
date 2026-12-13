"""Journal quotidien (fork Jarvis)."""

from __future__ import annotations

import datetime as dt

import pytest

from src.services import journal as svc


@pytest.mark.parametrize(
    ("brut", "attendu"), [("23:30", "23:30"), ("7h05", "07:05"), ("0H00", "00:00"), ("", None)]
)
def test_parse_heure(brut, attendu):
    assert svc.parse_heure(brut) == attendu


@pytest.mark.parametrize("brut", ["25:00", "7h", "minuit"])
def test_parse_heure_refuse(brut):
    with pytest.raises(svc.SaisieInvalide):
        svc.parse_heure(brut)


def test_duree_sommeil_passe_minuit():
    assert svc.duree_sommeil("23:30", "07:15") == 465
    assert svc.duree_sommeil("01:00", "08:00") == 420
    assert svc.duree_sommeil("23:00", None) is None


def test_normaliser_convertit_et_valide():
    v = svc.normaliser(
        {"poids_kg": "72,4", "focus_min": "45", "travail_redige": "  ", "nlh_pct": 30}
    )
    assert v["poids_kg"] == 72.4 and v["focus_min"] == 45 and v["nlh_pct"] == 30
    assert v["travail_redige"] is None
    with pytest.raises(svc.SaisieInvalide):
        svc.normaliser({"nlh_pct": 150})
    with pytest.raises(svc.SaisieInvalide):
        svc.normaliser({"poids_kg": "abc"})


def test_normaliser_seances():
    out = svc.normaliser_seances(
        [
            {"categorie": "Kiné", "duree_min": "30", "notes": "genou"},
            {"categorie": None, "duree_min": None, "notes": None},  # ligne vide ignorée
        ]
    )
    assert out == [{"categorie": "Kiné", "duree_min": 30, "notes": "genou"}]
    with pytest.raises(svc.SaisieInvalide):
        svc.normaliser_seances([{"categorie": "Natation", "duree_min": 30}])


def test_enregistrer_puis_modifier(db):
    svc.enregistrer(
        "2026-11-30",
        {"notions": "SQL", "coucher": "23:00", "lever": "07:00"},
        [{"categorie": "Salle de musculation", "duree_min": 60}],
    )
    svc.enregistrer("2026-11-30", {"notions": "SQL et index", "poids_kg": 70})  # séances gardées
    e = svc.lire("2026-11-30")
    assert e["notions"] == "SQL et index" and e["poids_kg"] == 70
    assert [s["categorie"] for s in e["seances"]] == ["Salle de musculation"]
    svc.enregistrer("2026-11-30", {}, [{"categorie": "Plein air · vélo", "duree_min": 90}])
    assert [s["categorie"] for s in svc.lire("2026-11-30")["seances"]] == ["Plein air · vélo"]
    assert len(svc.historique()) == 1
    svc.supprimer("2026-11-30")
    assert svc.lire("2026-11-30") is None


def test_historique_et_resume(db):
    svc.enregistrer("2026-11-20", {"poids_kg": 73})
    svc.enregistrer(
        "2026-11-28",
        {"poids_kg": 72.5, "focus_min": 120, "nlh_pct": 20},
        [
            {"categorie": "Salle de musculation", "duree_min": 60},
            {"categorie": "Kiné", "duree_min": 30},
        ],
    )
    svc.enregistrer(
        "2026-11-30",
        {
            "poids_kg": 72,
            "focus_min": 90,
            "nlh_pct": 25,
            "lever": "07:30",
            "notions": "x",
        },
        [{"categorie": "Plein air · piste", "duree_min": 40}],
    )
    svc.enregistrer("2026-11-29", {"coucher": "23:30"})  # nuit du 29 au 30
    semaine = svc.historique(7, dt.date(2026, 11, 30))
    assert [e["date_entry"] for e in semaine] == ["2026-11-30", "2026-11-29", "2026-11-28"]
    r = svc.resume(semaine)
    assert r["sport_min"] == 100 and r["seances"] == 2 and r["kine"] == 1  # kiné hors sport
    assert r["par_categorie"] == {"Salle de musculation": 60, "Kiné": 30, "Plein air · piste": 40}
    assert r["focus_min"] == 210
    assert r["poids_dernier"] == 72 and r["poids_variation"] == -0.5
    assert r["nlh_pct"] == 25 and r["sommeil_moy_min"] == 480 and r["notions"] == 1


def test_piscine_est_du_sport_pas_du_kine(db):
    svc.enregistrer(
        "2026-11-30",
        {},
        [{"categorie": "Piscine", "duree_min": 40}, {"categorie": "Kiné", "duree_min": 30}],
    )
    entree = svc.lire("2026-11-30")
    assert [s["categorie"] for s in entree["seances"]] == ["Piscine", "Kiné"]
    r = svc.resume([entree])
    assert r["sport_min"] == 40 and r["seances"] == 1 and r["kine"] == 1
    assert r["par_categorie"]["Piscine"] == 40


def test_sommeil_coucher_du_soir_et_lever_du_lendemain(db):
    """Lever le matin, coucher le soir : la nuit compte pour le jour du réveil, dans les deux ordres."""
    svc.enregistrer("2026-12-01", {"lever": "07:00", "coucher": "23:30"})
    assert svc.lire("2026-12-01")["sommeil_min"] is None  # pas de coucher la veille
    svc.enregistrer("2026-12-02", {"lever": "07:15"})
    assert svc.lire("2026-12-02")["sommeil_min"] == 465  # 23:30 → 07:15
    # Corriger le coucher du soir recalcule la nuit suivante.
    r = svc.enregistrer("2026-12-01", {"lever": "07:00", "coucher": "00:15"})
    assert r["sommeil_min"] is None and svc.lire("2026-12-02")["sommeil_min"] == 420
    # Effacer le lever efface le sommeil.
    svc.enregistrer("2026-12-02", {})
    assert svc.lire("2026-12-02")["sommeil_min"] is None


def test_pas_de_sport_declare_puis_annule_par_une_seance(db):
    from src.repositories import journal as repo
    from src.services import journal as svc

    svc.enregistrer("2026-12-08", {"sans_sport": True})
    assert svc.lire("2026-12-08")["sans_sport"] == 1
    svc.enregistrer(
        "2026-12-08", {"sans_sport": True}, [{"categorie": "Plein air · piste", "duree_min": 30}]
    )
    assert svc.lire("2026-12-08")["sans_sport"] == 0
    svc.enregistrer("2026-12-08", {"sans_sport": True}, [])
    from src.database.connection import db_session

    with db_session() as conn:
        repo.ajouter_seance(
            conn, "2026-12-08", {"categorie": "Autre", "duree_min": 20, "notes": None}
        )
    assert svc.lire("2026-12-08")["sans_sport"] == 0
