"""API /api/v1 de l'étape 2 : objectifs, tâches et chrono de concentration."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.services import concentration as conc
from src.services import journal as journal_svc
from src.services import objectifs as obj_svc

H = {"Authorization": "Bearer secret"}
JOUR = dt.date(2026, 12, 10)


@pytest.fixture
def horloge():
    return {"t": dt.datetime(2026, 12, 10, 14, 0, 0)}


@pytest.fixture
def client(db, monkeypatch, horloge):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "today_local", lambda: JOUR)
    monkeypatch.setattr(commun, "now_local", lambda: horloge["t"])
    return TestClient(app)


def _creer(client, **kw):
    corps = {"titre": "Valider le PPL", "domaine": "pilote", **kw}
    return client.post("/api/v1/objectifs", headers=H, json=corps)


# ─── Objectifs ───────────────────────────────────────────────────────


def test_routes_protegees(client):
    for methode, chemin in [("get", "/api/v1/objectifs"), ("get", "/api/v1/concentration")]:
        assert getattr(client, methode)(chemin).status_code == 401


def test_creer_et_lister_un_objectif(client):
    r = _creer(client, date_cible="2027-06-30")
    assert r.status_code == 201
    o = r.json()
    assert o["titre"] == "Valider le PPL" and o["domaine"] == "pilote" and o["etat"] == "ok"
    assert o["nb_taches"] == 0 and o["avancement"] == 0
    liste = client.get("/api/v1/objectifs", headers=H).json()
    assert liste["domaines"]["projet-perso"] == "Projet perso"
    assert [x["id"] for x in liste["objectifs"]] == [o["id"]]


@pytest.mark.parametrize(
    "corps, message",
    [
        ({"titre": "   ", "domaine": "sport"}, "titre est obligatoire"),
        ({"titre": "X", "domaine": "cuisine"}, "Domaine inconnu"),
        ({"titre": "X", "domaine": "sport", "date_cible": "31/12/2026"}, "Date cible invalide"),
    ],
)
def test_objectif_invalide(client, corps, message):
    r = client.post("/api/v1/objectifs", headers=H, json=corps)
    assert r.status_code == 422 and message in r.json()["detail"]


def test_modifier_objectif(client):
    oid = _creer(client).json()["id"]
    r = client.patch(
        f"/api/v1/objectifs/{oid}", headers=H, json={"titre": "PPL théorique", "domaine": "ecole"}
    )
    assert (
        r.status_code == 200
        and r.json()["titre"] == "PPL théorique"
        and r.json()["domaine"] == "ecole"
    )
    assert (
        client.patch(f"/api/v1/objectifs/{oid}", headers=H, json={"statut": "bof"}).status_code
        == 422
    )
    assert client.patch("/api/v1/objectifs/999", headers=H, json={"titre": "x"}).status_code == 404
    client.patch(f"/api/v1/objectifs/{oid}", headers=H, json={"statut": "abandonne"})
    assert client.get("/api/v1/objectifs", headers=H).json()["objectifs"] == []


def test_ancien_objectif_sans_domaine_range_par_pilier(db):
    o = {"pilier": "LOGOS", "domaine": None}
    assert obj_svc.domaine_de(o) == "ecole"
    assert obj_svc.domaine_de({"pilier": "RESONNANCE"}) == "autre"


# ─── Tâches ──────────────────────────────────────────────────────────


def test_taches_cocher_supprimer_restaurer(client):
    oid = _creer(client).json()["id"]
    t1 = client.post(
        f"/api/v1/objectifs/{oid}/taches", headers=H, json={"titre": "Visite médicale"}
    ).json()
    client.post(
        f"/api/v1/objectifs/{oid}/taches",
        headers=H,
        json={"titre": "Anglais", "date_echeance": "2026-12-20"},
    )
    assert len(client.get(f"/api/v1/objectifs/{oid}/taches", headers=H).json()["taches"]) == 2

    r = client.patch(f"/api/v1/taches/{t1['id']}", headers=H, json={"fait": True})
    assert r.status_code == 200 and r.json()["statut"] == "fait"
    o = client.get("/api/v1/objectifs", headers=H).json()["objectifs"][0]
    assert (o["nb_faites"], o["nb_taches"], o["avancement"]) == (1, 2, 0.5)

    avant = client.delete(f"/api/v1/taches/{t1['id']}", headers=H).json()
    assert avant["statut"] == "fait"
    assert len(client.get(f"/api/v1/objectifs/{oid}/taches", headers=H).json()["taches"]) == 1
    client.patch(
        f"/api/v1/taches/{t1['id']}", headers=H, json={"fait": True}
    )  # annuler la suppression
    assert len(client.get(f"/api/v1/objectifs/{oid}/taches", headers=H).json()["taches"]) == 2


def test_taches_erreurs(client):
    assert client.get("/api/v1/objectifs/999/taches", headers=H).status_code == 404
    assert (
        client.post("/api/v1/objectifs/999/taches", headers=H, json={"titre": "x"}).status_code
        == 404
    )
    assert client.patch("/api/v1/taches/999", headers=H, json={"fait": True}).status_code == 404
    assert client.delete("/api/v1/taches/999", headers=H).status_code == 404
    oid = _creer(client).json()["id"]
    r = client.post(
        f"/api/v1/objectifs/{oid}/taches", headers=H, json={"titre": "x", "date_echeance": "demain"}
    )
    assert r.status_code == 422 and "Échéance invalide" in r.json()["detail"]


def test_etat_retard_et_depasse_comme_le_compagnon():
    base = {"statut": "actif", "created_at": "2026-12-01 10:00:00", "date_cible": "2026-12-11"}
    # 90 % du temps écoulé, 0 tâche faite sur 2 : en retard
    assert obj_svc.etat({**base, "nb_taches": 2, "nb_faites": 0}, dt.date(2026, 12, 10)) == "retard"
    # date cible passée, pas fini : dépassé
    assert (
        obj_svc.etat({**base, "nb_taches": 2, "nb_faites": 1}, dt.date(2026, 12, 12)) == "depasse"
    )
    # à l'heure
    assert obj_svc.etat({**base, "nb_taches": 2, "nb_faites": 2}, dt.date(2026, 12, 10)) == "ok"
    # pas de tâche ou pas de date : jamais en retard
    assert obj_svc.etat({**base, "nb_taches": 0, "nb_faites": 0}, dt.date(2026, 12, 12)) == "ok"
    assert (
        obj_svc.etat(
            {**base, "date_cible": None, "nb_taches": 1, "nb_faites": 0}, dt.date(2026, 12, 12)
        )
        == "ok"
    )


# ─── Concentration ───────────────────────────────────────────────────


def test_chrono_demarrer_arreter_et_cumul_journal(client, horloge):
    journal_svc.enregistrer("2026-12-10", {"notions": "Graphes", "focus_min": 30})
    oid = _creer(client, domaine="ecole").json()["id"]

    r = client.post(
        "/api/v1/concentration/demarrer", headers=H, json={"domaine": "ecole", "objectif_id": oid}
    )
    assert r.status_code == 201
    active = r.json()["active"]
    assert active["domaine"] == "ecole" and active["objectif_id"] == oid and active["ecoule_s"] == 0
    assert client.post("/api/v1/concentration/demarrer", headers=H, json={}).status_code == 409

    horloge["t"] = dt.datetime(
        2026, 12, 10, 14, 25, 30
    )  # le chrono survit : l'état vient du serveur
    assert (
        client.get("/api/v1/concentration", headers=H).json()["active"]["ecoule_s"] == 25 * 60 + 30
    )

    r = client.post("/api/v1/concentration/arreter", headers=H).json()
    assert r["arretee"]["duree_min"] == 25.5 and r["active"] is None
    assert r["total_min"] == 25.5 and len(r["sessions"]) == 1
    assert r["journal_focus_min"] == 30 + 26  # cumul arrondi à la minute
    e = journal_svc.lire("2026-12-10")
    assert e["notions"] == "Graphes" and e["focus_min"] == 56  # les autres champs sont gardés
    assert client.post("/api/v1/concentration/arreter", headers=H).status_code == 409


def test_chrono_deux_sessions_s_additionnent(client, horloge):
    for debut, fin in [((9, 0), (9, 45)), ((10, 0), (10, 20))]:
        horloge["t"] = dt.datetime(2026, 12, 10, *debut)
        client.post("/api/v1/concentration/demarrer", headers=H, json={"domaine": "projet-perso"})
        horloge["t"] = dt.datetime(2026, 12, 10, *fin)
        client.post("/api/v1/concentration/arreter", headers=H)
    etat = client.get("/api/v1/concentration", headers=H).json()
    assert etat["total_min"] == 65 and [s["duree_min"] for s in etat["sessions"]] == [45, 20]
    assert journal_svc.lire("2026-12-10")["focus_min"] == 65


def test_chrono_erreurs(client):
    assert (
        client.post(
            "/api/v1/concentration/demarrer", headers=H, json={"domaine": "cuisine"}
        ).status_code
        == 422
    )
    r = client.post("/api/v1/concentration/demarrer", headers=H, json={"objectif_id": 999})
    assert r.status_code == 409 and "Objectif introuvable" in r.json()["detail"]


def test_cumul_plafonne_a_une_journee(db):
    journal_svc.enregistrer("2026-12-10", {"focus_min": 1430})
    assert conc.ajouter_au_journal("2026-12-10", 30) == 1440


def test_pause_et_reprise_dans_la_meme_minute(client, horloge):
    """Pause puis Reprendre en moins d'une minute : pas de conflit avec la contrainte d'unicité."""
    horloge["t"] = dt.datetime(2026, 12, 10, 16, 0, 5)
    client.post("/api/v1/concentration/demarrer", headers=H, json={})
    horloge["t"] = dt.datetime(2026, 12, 10, 16, 0, 35)
    client.post("/api/v1/concentration/arreter", headers=H)
    r = client.post("/api/v1/concentration/demarrer", headers=H, json={})
    assert r.status_code == 201
    assert r.json()["active"]["heure_debut"] == "16:00"  # heure réelle affichée
    horloge["t"] = dt.datetime(2026, 12, 10, 16, 1, 35)
    etat = client.post("/api/v1/concentration/arreter", headers=H).json()
    assert [s["duree_min"] for s in etat["sessions"]] == [0.5, 1.0]


def test_pause_du_chrono_partagee_entre_appareils(client, horloge):
    """Pause sur l'iPhone : le PC la voit, le compteur garde son temps et la reprise continue."""
    horloge["t"] = dt.datetime(2026, 12, 10, 9, 0, 0)
    client.post("/api/v1/concentration/demarrer", headers=H, json={"domaine": "ecole"})
    horloge["t"] = dt.datetime(2026, 12, 10, 10, 10, 0)
    assert client.post("/api/v1/concentration/pause", headers=H).status_code == 200
    assert client.post("/api/v1/concentration/pause", headers=H).status_code == 409

    horloge["t"] = dt.datetime(2026, 12, 10, 10, 30, 0)
    vu = _m(client).json()["concentration"]  # ce que relit l'autre appareil
    assert vu["active"] is None
    assert vu["en_pause"]["ecoule_s"] == 70 * 60 and vu["en_pause"]["domaine"] == "ecole"

    r = client.post("/api/v1/concentration/reprendre", headers=H).json()
    assert r["en_pause"] is None and r["active"]["domaine"] == "ecole"
    assert r["active"]["ecoule_s"] == 70 * 60
    assert client.post("/api/v1/concentration/reprendre", headers=H).status_code == 409

    horloge["t"] = dt.datetime(2026, 12, 10, 10, 40, 0)
    etat = client.post("/api/v1/concentration/pause", headers=H).json()
    assert etat["en_pause"]["ecoule_s"] == 80 * 60
    assert [s["duree_min"] for s in etat["sessions"]] == [70, 10]  # la pause n'est pas comptée
    etat = client.post("/api/v1/concentration/arreter", headers=H).json()
    assert etat["en_pause"] is None and etat["total_min"] == 80
    assert journal_svc.lire("2026-12-10")["focus_min"] == 80  # arrêter en pause n'ajoute rien
    assert client.post("/api/v1/concentration/arreter", headers=H).status_code == 409


def test_pause_du_chrono_oubliee_ou_remplacee(client, horloge):
    def pause():
        client.post("/api/v1/concentration/demarrer", headers=H, json={})
        horloge["t"] += dt.timedelta(minutes=20)
        assert client.post("/api/v1/concentration/pause", headers=H).json()["en_pause"]

    horloge["t"] = dt.datetime(2026, 12, 10, 9, 0, 0)
    pause()
    r = _m(client, "demarrer", travail_min=25, pause_min=5).json()  # le minuteur la remplace
    assert r["concentration"]["en_pause"] is None
    assert r["concentration"]["active"]["ecoule_s"] == 0
    assert client.post("/api/v1/concentration/pause", headers=H).status_code == 409
    _m(client, "arreter")

    pause()
    horloge["t"] = dt.datetime(2026, 12, 11, 9, 0, 0)  # le lendemain, elle est oubliée
    assert client.get("/api/v1/concentration", headers=H).json()["en_pause"] is None
    assert client.post("/api/v1/concentration/reprendre", headers=H).status_code == 409


# ─── Minuteur Pomodoro ───────────────────────────────────────────────


def _m(client, action="", **corps):
    chemin = "/api/v1/minuteur" + (f"/{action}" if action else "")
    r = client.post(chemin, headers=H, json=corps) if action else client.get(chemin, headers=H)
    return r


def test_pomodoro_travail_compte_pause_non(client, horloge):
    horloge["t"] = dt.datetime(2026, 12, 10, 9, 0, 0)
    r = _m(client, "demarrer", travail_min=25, pause_min=5, domaine="ecole")
    assert r.status_code == 200
    m = r.json()["minuteur"]
    assert m["phase"] == "travail" and m["reste_s"] == 25 * 60 and m["cycles"] == 0

    horloge["t"] = dt.datetime(2026, 12, 10, 9, 10, 0)
    assert _m(client).json()["minuteur"]["reste_s"] == 15 * 60  # calculé depuis le début en base

    # L'onglet a dormi : à 9 h 27, le travail est fini depuis 2 min et la pause a commencé à 9 h 25.
    horloge["t"] = dt.datetime(2026, 12, 10, 9, 27, 0)
    r = _m(client).json()
    m, c = r["minuteur"], r["concentration"]
    assert m["phase"] == "pause" and m["cycles"] == 1 and m["reste_s"] == 3 * 60
    assert m["evenements"] == ["fin-travail"]
    assert [s["duree_min"] for s in c["sessions"]] == [25.0]  # close à son heure de fin exacte
    assert journal_svc.lire("2026-12-10")["focus_min"] == 25

    # Fin de la pause : on attend l'utilisateur ; la pause n'a rien ajouté au journal.
    horloge["t"] = dt.datetime(2026, 12, 10, 9, 31, 0)
    m = _m(client).json()["minuteur"]
    assert m["phase"] == "pret" and m["evenements"] == ["fin-pause"]
    assert journal_svc.lire("2026-12-10")["focus_min"] == 25

    r = _m(client, "demarrer", travail_min=25, pause_min=5, domaine="ecole").json()["minuteur"]
    assert r["phase"] == "travail" and r["cycles"] == 1  # la série continue


def test_pomodoro_suspendre_reprendre(client, horloge):
    horloge["t"] = dt.datetime(2026, 12, 10, 14, 0, 0)
    _m(client, "demarrer", travail_min=25, pause_min=5)
    horloge["t"] = dt.datetime(2026, 12, 10, 14, 10, 0)
    m = _m(client, "pause").json()["minuteur"]
    assert m["phase"] == "suspendu" and m["reste_s"] == 15 * 60
    assert journal_svc.lire("2026-12-10")["focus_min"] == 10  # les 10 min faites sont comptées

    horloge["t"] = dt.datetime(2026, 12, 10, 14, 30, 0)  # 20 min de pause « café »
    assert _m(client).json()["minuteur"]["reste_s"] == 15 * 60  # le temps ne file pas
    m = _m(client, "reprendre").json()["minuteur"]
    assert m["phase"] == "travail" and m["reste_s"] == 15 * 60
    horloge["t"] = dt.datetime(2026, 12, 10, 14, 45, 0)
    m = _m(client).json()["minuteur"]
    assert m["phase"] == "pause" and m["cycles"] == 1
    assert journal_svc.lire("2026-12-10")["focus_min"] == 25


def test_pomodoro_pause_longue_et_passer(client, horloge):
    horloge["t"] = dt.datetime(2026, 12, 10, 8, 0, 0)
    _m(client, "demarrer", travail_min=1, pause_min=1, pause_longue=True)
    for i in range(1, 5):
        horloge["t"] += dt.timedelta(minutes=1)
        m = _m(client).json()["minuteur"]
        assert m["phase"] == "pause" and m["cycles"] == i
        attendu = 15 * 60 if i == 4 else 60
        assert m["duree_phase_s"] == attendu
        if i < 4:
            m = _m(client, "passer").json()["minuteur"]
            assert m["phase"] == "travail"
    assert _m(client, "arreter").json()["minuteur"]["phase"] == "inactif"
    assert _m(client, "passer").status_code == 409


def test_pomodoro_arreter_enregistre_et_remet_a_zero(client, horloge):
    horloge["t"] = dt.datetime(2026, 12, 10, 18, 0, 0)
    _m(client, "demarrer", travail_min=25, pause_min=5)
    assert _m(client, "demarrer").status_code == 409  # déjà lancé
    assert client.post("/api/v1/concentration/demarrer", headers=H, json={}).status_code == 409
    horloge["t"] = dt.datetime(2026, 12, 10, 18, 7, 0)
    r = _m(client, "arreter").json()
    assert r["minuteur"]["phase"] == "inactif" and r["minuteur"]["cycles"] == 0
    assert r["concentration"]["total_min"] == 7.0


@pytest.mark.parametrize("travail, pause", [(0, 5), (25, 181), (200, 5)])
def test_pomodoro_bornes(client, travail, pause):
    r = _m(client, "demarrer", travail_min=travail, pause_min=pause)
    assert r.status_code == 422 and "entre 1 et 180" in r.json()["detail"]


def test_pomodoro_action_inconnue(client):
    assert _m(client, "danser").status_code == 404
    assert _m(client, "reprendre").status_code == 409


# ─── Sport ───────────────────────────────────────────────────────────


def test_sport_tableau_et_ajout_rapide(client):
    journal_svc.enregistrer("2026-12-07", {"coucher": "23:00"})  # nuit du 7 au 8
    journal_svc.enregistrer(
        "2026-12-08",
        {"poids_kg": 72.4, "lever": "07:00"},
        [
            {"categorie": "Salle de musculation", "duree_min": 60},
            {"categorie": "Kiné", "duree_min": 30},
        ],
    )
    journal_svc.enregistrer("2026-11-20", {}, [{"categorie": "Plein air · vélo", "duree_min": 90}])
    r = client.get("/api/v1/sport", headers=H).json()
    assert r["kine"] == "Kiné" and "Plein air · piste" in r["categories"]
    assert r["semaine"]["seances"] == 1 and r["semaine"]["sport_min"] == 60  # kiné à part
    assert r["semaine"]["kine"] == 1
    assert r["mois"]["sport_min"] == 150 and r["mois"]["par_categorie"]["Plein air · vélo"] == 90
    assert len(r["courbe"]) == 14 and r["courbe"][-1]["date"] == "2026-12-10"
    jour8 = next(p for p in r["courbe"] if p["date"] == "2026-12-08")
    assert jour8 == {"date": "2026-12-08", "poids_kg": 72.4, "sommeil_min": 480}

    # Ajout rapide sur un jour sans journal : la séance compte et rien d'autre ne bouge.
    r = client.post(
        "/api/v1/sport/seances",
        headers=H,
        json={"categorie": "Plein air · piste", "duree_min": 40, "notes": "fractionné"},
    )
    assert r.status_code == 201
    assert r.json()["semaine"]["sport_min"] == 100
    assert [s["categorie"] for s in journal_svc.lire("2026-12-10")["seances"]] == [
        "Plein air · piste"
    ]
    # Une deuxième séance le même jour s'ajoute (sans remplacer la première).
    client.post("/api/v1/sport/seances", headers=H, json={"categorie": "Kiné", "duree_min": 20})
    assert len(journal_svc.lire("2026-12-10")["seances"]) == 2


def test_sport_erreurs_et_suppression(client):
    r = client.post("/api/v1/sport/seances", headers=H, json={"categorie": "Natation"})
    assert r.status_code == 422 and "Catégorie de séance inconnue" in r.json()["detail"]
    r = client.post("/api/v1/sport/seances", headers=H, json={"categorie": "", "duree_min": None})
    assert r.status_code == 422
    sid = client.post(
        "/api/v1/sport/seances", headers=H, json={"categorie": "Autre", "duree_min": 15}
    ).json()["seances"][0]["id"]
    assert client.delete(f"/api/v1/sport/seances/{sid}", headers=H).json()["seances"] == []
    assert client.delete(f"/api/v1/sport/seances/{sid}", headers=H).status_code == 404


def test_taches_libres_hors_objectif(client):
    """Section « Tâches » de la page Objectifs : tâches rattachées à aucun objectif."""
    r = client.post(
        "/api/v1/taches",
        headers=H,
        json={"titre": "Finir mobilijeune", "date_echeance": "2026-12-12"},
    )
    assert r.status_code == 201 and r.json()["objectif_id"] is None
    tid = r.json()["id"]
    client.post("/api/v1/taches", headers=H, json={"titre": "Sans date"})
    oid = _creer(client).json()["id"]
    client.post(f"/api/v1/objectifs/{oid}/taches", headers=H, json={"titre": "Dans un objectif"})
    titres = [t["titre"] for t in client.get("/api/v1/taches", headers=H).json()["taches"]]
    assert titres == ["Finir mobilijeune", "Sans date"]  # datée d'abord, pas celle de l'objectif
    client.patch(f"/api/v1/taches/{tid}", headers=H, json={"fait": True})
    taches = client.get("/api/v1/taches", headers=H).json()["taches"]
    assert [(t["titre"], t["statut"]) for t in taches] == [
        ("Sans date", "todo"),
        ("Finir mobilijeune", "fait"),
    ]
    assert (
        client.post(
            "/api/v1/taches", headers=H, json={"titre": "x", "date_echeance": "demain"}
        ).status_code
        == 422
    )


def test_taches_libres_avec_devoirs_et_examens(client):
    """Devoirs et examens figurent dans les tâches (et donc le calendrier), avec le code de l'UV."""
    cours = client.post(
        "/api/v1/ecole/cours",
        headers=H,
        json={"semestre": "A26", "code": "AI03", "intitule": "Qualité"},
    )
    assert cours.status_code == 201
    cid = next(c["id"] for c in cours.json()["cours"] if c["code"] == "AI03")
    client.post(
        "/api/v1/ecole/travaux",
        headers=H,
        json={"genre": "examen", "titre": "Final", "date_echeance": "2027-01-07", "cours_id": cid},
    )
    client.post(
        "/api/v1/taches", headers=H, json={"titre": "Courses", "date_echeance": "2027-01-02"}
    )
    taches = client.get("/api/v1/taches", headers=H).json()["taches"]
    assert [(t["titre"], t["genre"], t["cours"]) for t in taches] == [
        ("Courses", None, None),
        ("Final", "examen", "AI03"),
    ]


def test_tache_reporter_et_enlever_echeance(client):
    t = client.post(
        "/api/v1/taches",
        headers=H,
        json={"titre": "Appeler le garage", "date_echeance": "2026-12-08"},
    ).json()
    r = client.patch(f"/api/v1/taches/{t['id']}", headers=H, json={"date_echeance": "2026-12-11"})
    assert r.status_code == 200
    assert r.json()["date_echeance"] == "2026-12-11" and r.json()["statut"] == "todo"
    # Cocher seul ne touche pas l'échéance ; null l'enlève ; une date illisible donne 422.
    assert (
        client.patch(f"/api/v1/taches/{t['id']}", headers=H, json={"fait": True}).json()[
            "date_echeance"
        ]
        == "2026-12-11"
    )
    assert (
        client.patch(f"/api/v1/taches/{t['id']}", headers=H, json={"date_echeance": None}).json()[
            "date_echeance"
        ]
        is None
    )
    assert (
        client.patch(
            f"/api/v1/taches/{t['id']}", headers=H, json={"date_echeance": "demain"}
        ).status_code
        == 422
    )


def test_minuteur_interroge_par_plusieurs_ecrans_a_la_fois(client, horloge, monkeypatch):
    """Fin de séance vue au même instant par le PC, l'iPhone et l'iPad : comptée une seule fois."""
    import threading
    import time

    from src.services import concentration as conc_svc
    from src.services import minuteur as minuteur_svc

    horloge["t"] = dt.datetime(2026, 12, 10, 9, 0, 0)
    assert _m(client, "demarrer", travail_min=25, pause_min=5).status_code == 200
    arreter = conc_svc.arreter

    def arreter_lentement(maintenant):  # élargit la fenêtre où deux lectures se croisaient
        time.sleep(0.05)
        return arreter(maintenant)

    monkeypatch.setattr(conc_svc, "arreter", arreter_lentement)
    fin = dt.datetime(2026, 12, 10, 9, 26, 0)
    fils = [threading.Thread(target=minuteur_svc.avancer, args=(fin,)) for _ in range(6)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()

    horloge["t"] = fin
    m = _m(client).json()["minuteur"]
    assert m["phase"] == "pause" and m["cycles"] == 1
    assert journal_svc.lire("2026-12-10")["focus_min"] == 25


def test_deux_arrets_croises_ne_comptent_la_seance_qu_une_fois(db, monkeypatch):
    """Course reproduite à coup sûr : un second écran arrête la séance entre la lecture et la
    clôture du premier. La séance n'entre qu'une fois dans le journal."""
    debut, fin = dt.datetime(2026, 12, 10, 9, 0), dt.datetime(2026, 12, 10, 9, 25)
    conc.demarrer(debut, None, None)
    secondes = conc._secondes
    croise = []

    def autre_ecran_arrete_entre_temps(maintenant, session):
        if not croise:
            croise.append(True)
            conc.arreter(maintenant)  # l'autre écran, sur sa propre connexion
        return secondes(maintenant, session)

    monkeypatch.setattr(conc, "_secondes", autre_ecran_arrete_entre_temps)
    with pytest.raises(conc.ConcentrationImpossible):
        conc.arreter(fin)
    assert croise and journal_svc.lire("2026-12-10")["focus_min"] == 25


def test_domaines_des_pages_cachees_ne_sont_plus_proposes(monkeypatch):
    monkeypatch.setenv("JARVIS_PAGES_MASQUEES", "pilote,projet-perso")
    assert "pilote" not in obj_svc.domaines_visibles([])
    # un objectif déjà rangé dans un domaine caché garde son domaine
    visibles = obj_svc.domaines_visibles([{"domaine": "projet-perso"}])
    assert "projet-perso" in visibles and "pilote" not in visibles and "sport" in visibles
    monkeypatch.delenv("JARVIS_PAGES_MASQUEES")
    assert len(obj_svc.domaines_visibles([])) == len(obj_svc.DOMAINES)
