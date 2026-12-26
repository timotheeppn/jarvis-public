"""Compagnon Jarvis niveau 1 : règles pures, sans base."""

from __future__ import annotations

import datetime as dt

from src.jarvis import compagnon as c

MIDI = dt.datetime(2026, 12, 10, 12, 0)
SOIR = dt.datetime(2026, 12, 10, 21, 30)
COMPLET = {
    "travail_redige": "x",
    "notions": "y",
    "focus_min": 60,
    "poids_kg": 72,
    "coucher": "23:00",
    "lever": "07:00",
}


def codes(donnees, maintenant=MIDI):
    return [m.code for m in c.messages(donnees, maintenant)]


def seance(date, categorie="Salle de musculation"):
    return {"date_entry": date, "categorie": categorie, "duree_min": 60}


def test_progression():
    assert c.progression(None) == (0, 5)
    assert c.progression({**COMPLET, "notions": ""}) == (4, 5)
    # Le poids n'est plus attendu chaque jour (pesées datées sur la page Sport).
    assert c.progression({**COMPLET, "poids_kg": None}) == (5, 5)


def test_hier_vide_ou_incomplet():
    base = {"seances": [seance("2026-12-09")]}
    assert codes({**base, "hier": COMPLET}) == []
    msg = c.messages({**base, "hier": None}, MIDI)[0]
    assert msg.code == "hier-incomplet" and "rien noté" in msg.texte
    msg = c.messages({**base, "hier": {**COMPLET, "focus_min": None, "lever": None}}, MIDI)[0]
    assert "le temps de concentration et l'heure de lever" in msg.texte


def test_rappel_du_soir_seulement_apres_20h():
    base = {"hier": COMPLET, "seances": [seance("2026-12-09")], "aujourdhui": {"notions": "z"}}
    assert "soir-incomplet" not in codes(base, MIDI)
    msg = next(m for m in c.messages(base, SOIR) if m.code == "soir-incomplet")
    assert "1 champ(s) sur 5" in msg.texte and "21:30" in msg.texte
    assert "soir-incomplet" not in codes({**base, "aujourdhui": COMPLET}, SOIR)


def test_sport_kine_ne_compte_pas():
    base = {"hier": COMPLET}
    assert codes({**base, "seances": []}) == ["sport-aucun"]
    assert codes({**base, "seances": [seance("2026-12-08")]}) == []
    pause = c.messages(
        {**base, "seances": [seance("2026-12-05"), seance("2026-12-09", "Kiné")]}, MIDI
    )
    assert [m.code for m in pause] == ["sport-pause"] and "5 jours" in pause[0].texte


def test_sommeil_court_sur_la_semaine():
    base = {"hier": COMPLET, "seances": [seance("2026-12-09")]}
    court = [{"sommeil_min": 380}, {"sommeil_min": 400}, {"sommeil_min": 410}]
    assert codes({**base, "semaine": court[:2]}) == []  # pas assez de jours
    msg = c.messages({**base, "semaine": court}, MIDI)[0]
    assert msg.code == "sommeil-court" and "6 h 37" in msg.texte
    assert codes({**base, "semaine": [{"sommeil_min": 450}] * 3}) == []


def test_objectif_en_retard_ou_depasse():
    base = {"hier": COMPLET, "seances": [seance("2026-12-09")]}
    obj = {
        "id": 1,
        "titre": "NLH v1",
        "statut": "actif",
        "created_at": "2026-12-01 10:00:00",
        "date_cible": "2026-12-21",
        "nb_taches": 10,
        "nb_faites": 1,
    }
    # 9 jours sur 20 écoulés (45 %), 10 % des tâches : en retard
    msg = c.messages({**base, "objectifs": [obj]}, MIDI)[0]
    assert msg.code == "objectif-retard-1" and "10 % des tâches faites pour 45 %" in msg.texte
    assert codes({**base, "objectifs": [{**obj, "nb_faites": 4}]}) == []
    assert codes({**base, "objectifs": [{**obj, "date_cible": "2026-12-09"}]}) == [
        "objectif-depasse-1"
    ]
    assert codes({**base, "objectifs": [{**obj, "date_cible": None}]}) == []


def test_taches_du_jour_et_retard():
    base = {"hier": COMPLET, "seances": [seance("2026-12-09")]}
    taches = [
        {"titre": "a", "statut": "todo", "date_echeance": "2026-12-10", "important": 0},
        {"titre": "b", "statut": "en_cours", "date_echeance": "2026-12-08", "important": 1},
        {"titre": "c", "statut": "fait", "date_echeance": "2026-12-10", "important": 0},
    ]
    msg = c.messages({**base, "taches": taches}, MIDI)[0]
    assert (
        msg.niveau == "alerte" and msg.texte == "2 tâche(s) à faire aujourd'hui, dont 1 en retard."
    )
    taches[1]["important"] = 0  # révision ou petite tâche ratée : pas d'alerte
    msg = c.messages({**base, "taches": taches}, MIDI)[0]
    assert msg.niveau == "info" and msg.texte == "1 tâche(s) à faire aujourd'hui."


def test_pilote_date_limite_proche():
    base = {"hier": COMPLET, "seances": [seance("2026-12-09")]}
    progs = [
        {"id": 1, "nom": "Luxair", "statut": "À surveiller", "date_limite": "2026-12-20"},
        {"id": 2, "nom": "Loin", "statut": "À surveiller", "date_limite": "2027-03-01"},
        {"id": 3, "nom": "Fermé", "statut": "Fermé", "date_limite": "2026-12-12"},
    ]
    assert codes({**base, "programmes": progs}) == ["pilote-1"]


def test_ordre_alerte_avant_info_et_reponse():
    msgs = c.messages(
        {
            "hier": None,
            "seances": [],
            "taches": [
                {
                    "titre": "a",
                    "statut": "todo",
                    "date_echeance": "2026-12-01",
                    "important": 1,
                }
            ],
        },
        MIDI,
    )
    assert [m.niveau for m in msgs] == ["alerte", "attention", "info"]
    rep = c.repondre("ça va ?", msgs)
    assert rep.startswith("Je fonctionne pour l'instant sans IA") and rep.count("\n- ") == 3
    assert c.repondre("ça va ?", []) == "Tout est à jour. Rien à signaler pour l'instant."
