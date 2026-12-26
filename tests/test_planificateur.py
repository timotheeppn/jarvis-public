"""Planificateur : placement des tâches dans les créneaux libres, plan en base, envoi au Calendrier."""

from __future__ import annotations

import datetime as dt

from src.cerveau import regles
from src.services import planificateur as pl

JOUR = dt.date(2026, 12, 9)
AVANT = dt.datetime(2026, 12, 9, 7, 0)  # avant le début de la journée


def h(texte: str) -> int:
    return pl._min(texte)


def tache(conn, titre, **champs) -> int:
    champs = {"titre": titre, **champs}
    cols = ", ".join(champs)
    cur = conn.execute(
        f"INSERT INTO taches ({cols}) VALUES ({', '.join('?' * len(champs))})",
        tuple(champs.values()),
    )
    return cur.lastrowid


# ─── Calculs purs ─────────────────────────────────────────────────────────────


def test_duree_lue_dans_le_titre_la_description_ou_par_defaut():
    assert pl.duree_tache({"titre": "AI03 · Fiche : tests (1 h 30)"}) == 90
    assert pl.duree_tache({"titre": "LH16 · anglais (45 min)"}) == 45
    assert pl.duree_tache({"titre": "DM MT90 ~2h"}) == 120
    assert (
        pl.duree_tache({"titre": "DM", "description": "Note du jour · durée estimée : 50 min"})
        == 50
    )
    assert pl.duree_tache({"titre": "contacter dritan"}) == pl.DUREE_DEFAUT
    # une heure n'est pas une durée ; une durée énorme est plafonnée
    assert pl.duree_tache({"titre": "9h30 kiné demain"}) == pl.DUREE_DEFAUT
    assert pl.duree_tache({"titre": "Projet ~8h"}) == pl.DUREE_MAX_JOUR


def test_urgence_en_retard_puis_bientot_puis_sans_date():
    taches = [
        {"id": 1, "titre": "sans date", "priorite": 1},
        {"id": 2, "titre": "dans 10 jours", "date_echeance": "2026-12-19", "priorite": 1},
        {"id": 3, "titre": "en retard", "date_echeance": "2026-12-01", "priorite": 3},
        {"id": 4, "titre": "demain, prio 1", "date_echeance": "2026-12-10", "priorite": 1},
        {"id": 5, "titre": "demain, prio 3", "date_echeance": "2026-12-10", "priorite": 3},
    ]
    ordre = [t["id"] for t in sorted(taches, key=lambda t: pl.urgence(t, JOUR))]
    assert ordre == [3, 4, 5, 2, 1]


def test_libres_enleve_repas_et_rendez_vous_avec_battement():
    trous = pl.libres(h("08:00"), h("22:00"), [(h("10:00"), h("11:00"))])
    assert trous == [
        (h("08:00"), h("09:50")),
        (h("11:10"), h("12:00")),
        (h("13:00"), h("19:00")),
        (h("20:00"), h("22:00")),
    ]


def test_libres_ignore_les_trous_trop_courts():
    assert pl.libres(h("08:00"), h("08:20"), []) == []


def test_placer_coupe_une_longue_tache_et_garde_un_battement():
    taches = [{"id": 1, "titre": "Projet ~3h", "priorite": 2}, {"id": 2, "titre": "Mail (30 min)"}]
    sessions = pl.placer(taches, [(h("13:00"), h("19:00"))], JOUR)
    # sans échéance toutes les deux : la priorité 2 passe avant la 3 (défaut)
    assert [(s.tache_id, pl._hhmm(s.debut)) for s in sessions] == [
        (1, "13:00"),
        (1, "15:10"),
        (2, "16:20"),
    ]
    par_tache = {}
    for s in sessions:
        par_tache.setdefault(s.tache_id, []).append(s.fin - s.debut)
    assert par_tache[1] == [120, 60]  # coupée : 2 h au plus d'affilée
    assert par_tache[2] == [30]
    for a, b in zip(sessions, sessions[1:], strict=False):
        assert b.debut - a.fin >= pl.BATTEMENT


def test_placer_ne_laisse_pas_de_reliquat_minuscule():
    trous = [(h("08:00"), h("08:25")), (h("09:00"), h("10:00"))]
    sessions = pl.placer([{"id": 1, "titre": "Mail (30 min)"}], trous, JOUR)
    assert [(pl._hhmm(s.debut), pl._hhmm(s.fin)) for s in sessions] == [("09:00", "09:30")]


def test_placer_ne_force_pas_une_session_trop_courte():
    sessions = pl.placer([{"id": 1, "titre": "Long ~1h"}], [(h("08:00"), h("08:20"))], JOUR)
    assert sessions == []


# ─── Base ─────────────────────────────────────────────────────────────────────


def test_planifier_place_les_taches_et_evite_les_rendez_vous(conn):
    urgente = tache(conn, "DM MT90 ~2h", date_echeance="2026-12-09", priorite=1)
    tache(conn, "Lire un article")
    tache(conn, "Examen AI03", genre="examen", date_echeance="2026-12-09")
    tache(conn, "Fait", statut="fait")
    tache(conn, "Plus tard", date_debut="2026-12-20")
    conn.execute(
        "INSERT INTO rendez_vous (titre, date, heure_debut, heure_fin) VALUES ('Kiné', ?, '08:30', '09:30')",
        (JOUR.isoformat(),),
    )
    plan = pl.planifier(conn, JOUR, AVANT, evenements=[])
    titres = {c["titre"] for c in plan}
    assert titres == {"DM MT90 ~2h", "Lire un article"}
    premier = plan[0]
    # après le kiné : 20 min de trajet (règle R-TRAJET) + 10 min de battement
    assert premier["tache_id"] == urgente and premier["debut"] == "10:00"
    for c in plan:
        assert not (c["debut"] < "10:00" and c["fin"] > "08:00")


def test_evenements_de_l_agenda_bloquent_sauf_journees_et_sessions_du_plan(conn):
    tache(conn, "Travail ~1h")
    evenements = [
        {"uid": "a", "journee": False, "debut": "2026-12-09T08:00", "fin": "2026-12-09T12:00"},
        {"uid": "b", "journee": True, "debut": "2026-12-09", "fin": "2026-12-10"},
        {
            "uid": "jarvis-plan-3@jarvis",
            "journee": False,
            "debut": "2026-12-09T13:00",
            "fin": "2026-12-09T15:00",
        },
    ]
    plan = pl.planifier(conn, JOUR, AVANT, evenements)
    assert [(c["debut"], c["fin"]) for c in plan] == [("13:00", "14:00")]


def test_aujourd_hui_commence_au_prochain_quart_d_heure_et_garde_le_passe(conn):
    t = tache(conn, "Révision ~1h")
    pl.planifier(conn, JOUR, AVANT, [])
    assert pl.plan(conn, JOUR)[0]["debut"] == "08:00"
    plan = pl.planifier(conn, JOUR, dt.datetime(2026, 12, 9, 8, 20), [])
    # la session commencée (08:00-09:00) est gardée ; rien n'est replacé par-dessus
    assert [(c["tache_id"], c["debut"]) for c in plan if c["tache_id"] == t][0] == (t, "08:00")
    assert all(c["debut"] >= "09:10" for c in plan if c["debut"] != "08:00")


def test_replanifier_ne_replace_pas_une_session_gardee(conn):
    """Un plan refait l'après-midi (rendez-vous ajouté) : la tâche faite le matin n'est pas
    replacée, celle à moitié faite n'est replacée que pour ce qu'il en reste."""
    courte = tache(conn, "Anglais ~1h", priorite=1)
    longue = tache(conn, "Fiche ~3h", priorite=2)
    pl.planifier(conn, JOUR, AVANT, [])
    plan = pl.planifier(conn, JOUR, dt.datetime(2026, 12, 9, 9, 30), [])
    minutes = {
        t: sum(h(c["fin"]) - h(c["debut"]) for c in plan if c["tache_id"] == t)
        for t in (courte, longue)
    }
    assert minutes == {courte: 60, longue: 180}


def test_retirer_empeche_de_replacer_la_tache_ce_jour_la(conn):
    tache(conn, "A")
    b = tache(conn, "B")
    plan = pl.planifier(conn, JOUR, AVANT, [])
    session_b = next(c for c in plan if c["tache_id"] == b)
    assert pl.retirer(conn, session_b["id"])
    assert not pl.retirer(conn, session_b["id"])
    plan = pl.planifier(conn, JOUR, AVANT, [])
    assert b not in {c["tache_id"] for c in plan}


def test_jour_passe_non_replanifie(conn):
    tache(conn, "A")
    assert pl.planifier(conn, JOUR, dt.datetime(2026, 12, 10, 9, 0), []) == []


# ─── Calendrier ───────────────────────────────────────────────────────────────


class FauxAgenda:
    def __init__(self):
        self.items: dict[str, str] = {}

    def ecrire(self, href, ics, etag=None):
        self.items[href] = ics
        return f'"{len(self.items)}"'

    def supprimer(self, href):
        self.items.pop(href, None)


def test_synchroniser_plan_envoie_remplace_et_retire(conn):
    tache(conn, "A ~1h")
    b = tache(conn, "B ~1h")
    depot = FauxAgenda()
    pl.planifier(conn, JOUR, AVANT, [])
    assert pl.synchroniser_plan(conn, depot)["plan_envoyes"] == 2
    assert all("SUMMARY:▸" in ics for ics in depot.items.values())
    assert pl.synchroniser_plan(conn, depot) == {}  # rien n'a changé

    session_b = next(c for c in pl.plan(conn, JOUR) if c["tache_id"] == b)
    pl.retirer(conn, session_b["id"])
    pl.planifier(conn, JOUR, AVANT, [])  # nouveau plan : les anciennes sessions sont effacées
    bilan = pl.synchroniser_plan(conn, depot)
    assert bilan["plan_retires"] == 2 and bilan["plan_envoyes"] == 1
    assert len(depot.items) == 1
    restantes = conn.execute(
        "SELECT statut, count(*) FROM plan_creneaux GROUP BY statut"
    ).fetchall()
    assert dict(map(tuple, restantes)) == {"prevu": 1, "retire": 1}


# ─── API ──────────────────────────────────────────────────────────────────────


def test_api_plan(db, monkeypatch):
    from fastapi.testclient import TestClient

    from src.api.main import app
    from src.api.routes import commun

    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "now_local", lambda: dt.datetime(2026, 12, 9, 7, 0))
    monkeypatch.delenv("JARVIS_AGENDA", raising=False)
    client, H = TestClient(app), {"Authorization": "Bearer secret"}
    from src.database.connection import db_session

    with db_session() as c:
        tache(c, "DM ~1h")
    demain = "2026-12-10"
    monkeypatch.setattr(commun, "today_local", lambda: dt.date(2026, 12, 9))
    vide = client.get(f"/api/v1/plan?date={demain}", headers=H).json()
    assert vide["creneaux"] == [] and vide["modifiable"] is True
    assert client.get("/api/v1/plan?date=2026-12-08", headers=H).json()["modifiable"] is False
    r = client.post(f"/api/v1/plan?date={demain}", headers=H).json()
    assert [(c["titre"], c["debut"], c["fin"]) for c in r["creneaux"]] == [
        ("DM ~1h", "08:00", "09:00")
    ]
    cid = r["creneaux"][0]["id"]
    assert client.delete(f"/api/v1/plan/creneaux/{cid}", headers=H).json() == {"ok": True}
    assert client.delete(f"/api/v1/plan/creneaux/{cid}", headers=H).status_code == 404
    assert client.get(f"/api/v1/plan?date={demain}", headers=H).json()["creneaux"] == []


def test_le_plan_commence_a_l_heure_reglee(conn):
    tache(conn, "Rapport ~1h")
    assert pl.planifier(conn, JOUR, AVANT, [])[0]["debut"] == "08:00"
    regles.regler(conn, "debut_plan", "12h")
    assert pl.planifier(conn, JOUR, AVANT, [])[0]["debut"] == "13:00"  # après le repas
