"""Plan de révisions adapté à ce qui est vraiment fait (plan_revisions.py, revisions.py)."""

from __future__ import annotations

import datetime as dt
import json

import pytest

from src.cerveau import discussion, regles
from src.repositories import objectifs as repo
from src.services import examens, revisions
from src.services import plan_revisions as calcul
from src.services import planificateur as pl

# 4 jours : MA10 a le plus d'heures ; repos le 9 ; 15 min d'anglais chaque jour ; une démarche unique
E = lambda i, uv, titre, h: {"id": i, "uv": uv, "titre": titre, "heures": h}  # noqa: E731
PLAN = {
    "nom": "Révisions",
    "jours": [
        {
            "date": "2026-03-07",
            "taches": [
                E("a", "MA10", "Fiche", 1),
                E("mail", "MA10", "Demander le corrigé", 0.25),
                E("en7", "LA10", "15 min d'anglais", 0.25),
            ],
        },
        {
            "date": "2026-03-08",
            "taches": [E("b", "PH10", "Fiche", 1), E("en8", "LA10", "15 min d'anglais", 0.25)],
        },
        {"date": "2026-03-09", "taches": []},
        {
            "date": "2026-03-10",
            "taches": [
                E("c", "MA10", "Annale", 2),
                E("d", "PH10", "Annale", 1),
                E("en10", "LA10", "15 min d'anglais", 0.25),
            ],
        },
    ],
}
PLANS = {"p": PLAN}
J7, J8, J9, J10 = (dt.date(2026, 3, j) for j in (7, 8, 9, 10))


def _titres(conn, jour, statut="todo"):
    return [
        r[0]
        for r in conn.execute(
            "SELECT titre FROM taches WHERE date_echeance = ? AND statut = ? ORDER BY id",
            (jour.isoformat(), statut),
        )
    ]


def _cocher(conn, element):
    tid = conn.execute(
        "SELECT tache_id FROM revisions_taches WHERE element = ?", (element,)
    ).fetchone()[0]
    repo.maj_statut_tache(conn, tid, True)


def _faits(conn, jour):
    return revisions.bilan(conn, "p", PLAN, jour).faits


# ─── Calcul pur ───────────────────────────────────────────────────────────────


def test_a_jour_le_plan_est_suivi_tel_quel():
    p = calcul.projeter(PLAN, {"MA10": 60}, J8)
    assert p.a_jour and p.laisse == {}
    assert [e["id"] for e in p.jours["2026-03-08"]] == ["b", "en8"]
    assert [e["id"] for e in p.jours["2026-03-10"]] == ["c", "d", "en10"]


def test_en_retard_les_creneaux_restants_sont_redistribues():
    p = calcul.projeter(PLAN, {}, J8)
    assert not p.a_jour
    # Même nombre de créneaux qu'au départ, repos gardé, anglais inchangé
    assert sorted(p.jours) == ["2026-03-08", "2026-03-10"]
    # UV la plus chargée d'abord, par sa première étape ; puis la moins avancée
    assert [(e["uv"], e["titre"], e["heures"]) for e in p.jours["2026-03-08"]] == [
        ("MA10", "Fiche", 1),
        ("LA10", "15 min d'anglais", 0.25),
    ]
    assert [(e["uv"], e["titre"]) for e in p.jours["2026-03-10"]] == [
        ("MA10", "Annale"),
        ("PH10", "Fiche"),
        ("LA10", "15 min d'anglais"),
    ]
    assert p.laisse == {"PH10": 60}


def test_une_uv_couverte_laisse_sa_place():
    p = calcul.projeter(PLAN, {"MA10": 180, "PH10": 0}, J10)
    assert [e["uv"] for e in p.jours["2026-03-10"]] == ["PH10", "LA10"]
    assert p.laisse == {}


def _plan(*lignes):
    """Une séance de 2 h par (jour de mars, UV)."""
    jours = {}
    for i, (j, uv) in enumerate(lignes):
        jours.setdefault(f"2026-03-{j:02d}", []).append(E(str(i), uv, "Annale", 2))
    return {"nom": "R", "jours": [{"date": d, "taches": t} for d, t in jours.items()]}


def _uvs(projection):
    return [(d[-2:], e["uv"]) for d, es in sorted(projection.jours.items()) for e in es]


def test_aucune_seance_apres_l_examen():
    # MA10 finit le 10 dans le plan (examen le 11), PH10 le 14 : rien de MA10 ensuite
    plan = _plan((7, "MA10"), (8, "MA10"), (9, "PH10"), (10, "MA10"), (12, "PH10"), (14, "PH10"))
    p = calcul.projeter(plan, {}, J9)
    assert _uvs(p) == [("09", "MA10"), ("10", "MA10"), ("12", "PH10"), ("14", "PH10")]
    assert p.laisse == {"MA10": 120, "PH10": 120}


def test_les_creneaux_d_avant_examen_vont_a_l_uv_qui_n_en_aura_plus():
    # PH10, plus chargée, a encore 3 créneaux après l'examen de MA10 : elle lui laisse les premiers
    plan = _plan(
        (7, "MA10"), (7, "PH10"), (8, "MA10"), (9, "PH10"), (10, "MA10"),
        (12, "PH10"), (13, "PH10"), (14, "PH10"),
    )  # fmt: skip
    p = calcul.projeter(plan, {"PH10": 240}, J8)
    assert [uv for d, uv in _uvs(p) if d <= "10"] == ["MA10"] * 3
    assert p.laisse == {}


def test_creneau_libre_quand_les_examens_restants_sont_prets():
    plan = _plan((7, "MA10"), (8, "MA10"), (10, "PH10"))
    p = calcul.projeter(plan, {"PH10": 120}, J8)
    assert _uvs(p) == [("08", "MA10")]
    assert p.laisse == {"MA10": 120}


def test_la_date_d_examen_connue_passe_avant_la_fin_du_plan():
    plan = _plan((7, "MA10"), (8, "MA10"), (9, "PH10"), (10, "PH10"), (12, "PH10"))
    # Examen de MA10 le 11 : des séances possibles jusqu'au 10, pas le 12
    assert ("12", "MA10") not in _uvs(calcul.projeter(plan, {}, J9, {"MA10": "2026-03-11"}))
    assert "MA10" in [uv for _, uv in _uvs(calcul.projeter(plan, {}, J9, {"MA10": "2026-03-11"}))]
    # Examen avancé au 9 : plus rien de PH10 ensuite
    p = calcul.projeter(plan, {}, J8, {"PH10": "2026-03-09"})
    assert all(d <= "09" for d, uv in _uvs(p) if uv == "PH10")


def test_la_relecture_du_jour_de_l_examen_n_est_pas_redistribuee():
    # MA10 est presque finie, PH10 en retard : la relecture de MA10 du 10, jour de son examen, reste
    plan = _plan((7, "PH10"), (8, "MA10"), (9, "PH10"), (10, "MA10"), (12, "PH10"))
    p = calcul.projeter(plan, {"MA10": 240}, J9, {"MA10": "2026-03-10"})
    assert _uvs(p) == [("09", "PH10"), ("10", "MA10"), ("12", "PH10")]
    assert p.jours["2026-03-10"][0]["id"] == "3"
    assert p.laisse == {"PH10": 120}


@pytest.mark.parametrize(
    ("titre", "attendu"),
    [
        ("Final MA10 14h", (840, 960)),
        ("final 11H 13H", (660, 780)),
        ("Final 08:00–10:00 (MA10)", (480, 600)),
        ("Final MA10 17 h 45-19 h 45", (1065, 1185)),
        ("Final MA10 (2 h)", None),
        ("Final MA10", None),
    ],
)
def test_heure_d_examen_lue_dans_le_titre(titre, attendu):
    assert examens.horaire(titre) == attendu


# ─── En base ──────────────────────────────────────────────────────────────────


def test_seances_ratees_retirees_et_plan_recalcule_chaque_matin(conn):
    assert revisions.creer_taches_du_jour(conn, J7, PLANS) == 3
    # Rien de coché : le lendemain, la séance et l'anglais disparaissent, la démarche unique reste
    assert revisions.creer_taches_du_jour(conn, J8, PLANS) == 2
    assert _titres(conn, J7) == ["MA10 · Demander le corrigé (15 min)"]
    assert _titres(conn, J8) == ["MA10 · Fiche (1 h)", "LA10 · 15 min d'anglais"]
    assert revisions.creer_taches_du_jour(conn, J8, PLANS) == 0
    _cocher(conn, "2026-03-08+0")
    assert _faits(conn, J8) == {"MA10": 60}
    assert revisions.creer_taches_du_jour(conn, J9, PLANS) == 0  # jour de repos
    revisions.creer_taches_du_jour(conn, J10, PLANS)
    assert _titres(conn, J10)[0] == "MA10 · Annale (2 h)"


def test_petite_tache_retiree_apres_l_examen(conn):
    revisions.creer_taches_du_jour(conn, J7, PLANS)
    conn.execute(
        "INSERT INTO taches (titre, genre, date_echeance, statut) "
        "VALUES ('Final MA10 14h', 'examen', ?, 'fait')",
        (J8.isoformat(),),
    )
    corrige = ["MA10 · Demander le corrigé (15 min)"]
    revisions.creer_taches_du_jour(conn, J8, PLANS)
    assert _titres(conn, J7) == corrige  # le jour de l'examen, encore utile
    revisions.creer_taches_du_jour(conn, J9, PLANS)
    assert _titres(conn, J7) == []


def test_seance_repoussee_par_tim_reste(conn):
    revisions.creer_taches_du_jour(conn, J7, PLANS)
    tid = conn.execute("SELECT tache_id FROM revisions_taches WHERE element = 'a'").fetchone()[0]
    repo.maj_echeance_tache(conn, tid, "2026-03-09")
    revisions.creer_taches_du_jour(conn, J8, PLANS)
    assert repo.tache(conn, tid)["statut"] == "todo"


def test_temps_declare_compte_une_seule_fois_avec_les_seances_cochees(conn):
    revisions.creer_taches_du_jour(conn, J7, PLANS)
    assert revisions.noter(conn, "ma10", J7, 90, J7, PLANS)
    assert _titres(conn, J7, "fait") == ["MA10 · Fiche (1 h)"]  # la séance du jour est cochée
    assert _faits(conn, J7) == {"MA10": 90}
    assert not revisions.noter(conn, "MA10", J7, 90, J7, PLANS)  # déjà noté
    assert revisions.noter(conn, "MA10", J7, 0, J7, PLANS)  # effacé : reste la séance cochée
    assert _faits(conn, J7) == {"MA10": 60}


@pytest.mark.parametrize(
    ("uv", "jour", "minutes"),
    [("ZZ99", J7, 60), ("MA10", J8, 60), ("MA10", dt.date(2026, 3, 1), 60), ("MA10", J7, 900)],
)
def test_declaration_refusee(conn, uv, jour, minutes):
    with pytest.raises(revisions.RevisionInvalide):
        revisions.noter(conn, uv, jour, minutes, J7, PLANS)


def _chrono(conn, jour, minutes, domaine="ecole"):
    conn.execute(
        "INSERT INTO focus_sessions (date_session, heure_debut, duree_min, domaine, source) "
        "VALUES (?, '10:00', ?, ?, 'manual')",
        (jour.isoformat(), minutes, domaine),
    )


def test_chrono_et_journal_servent_de_signe(conn):
    _chrono(conn, J7, 80)
    _chrono(conn, J8, 50)
    _chrono(conn, J9, 60, "projet-perso")
    conn.execute(
        "INSERT INTO journal_quotidien (date_entry, travail_redige) VALUES (?, 'Avancé MA10 et ph10')",
        (J7.isoformat(),),
    )
    b = revisions.bilan(conn, "p", PLAN, J9)
    assert b.faits == {"MA10": 40, "PH10": 40}  # partagé entre les UV citées
    assert b.a_preciser == [{"date": "2026-03-08", "minutes": 50}]  # laquelle ?
    revisions.noter(conn, "PH10", J8, 50, J9, PLANS)
    b = revisions.bilan(conn, "p", PLAN, J9)
    assert (b.faits, b.a_preciser) == ({"MA10": 40, "PH10": 90}, [])


def test_resume_et_etat_pour_claude(conn, monkeypatch):
    monkeypatch.setattr(revisions, "plans", lambda: PLANS)
    revisions.creer_taches_du_jour(conn, J7)
    revisions.creer_taches_du_jour(conn, J8)
    (r,) = revisions.resume(conn, J8)
    assert not r["a_jour"]
    assert [s["titre"] for s in r["aujourdhui"]] == [
        "MA10 · Fiche (1 h)",
        "LA10 · 15 min d'anglais",
    ]
    assert [j["date"] for j in r["prochains"]] == ["2026-03-10"]
    assert r["laisse"] == [{"uv": "PH10", "minutes": 60}]
    texte = "\n".join(revisions.pour_claude(conn, J8))
    assert "en retard" in texte and "MA10 0 min / 3 h" in texte and "Ne rentre plus" in texte
    assert revisions.pour_claude(conn, dt.date(2026, 4, 1)) == []  # plan fini


def test_noter_une_revision_depuis_la_discussion(conn, monkeypatch):
    monkeypatch.setattr(revisions, "plans", lambda: PLANS)
    midi = dt.datetime(2026, 3, 8, 12, 0)

    def dire(titre, valeur, date="2026-03-07"):
        a = {"type": "noter_revision", "titre": titre, "valeur": valeur, "date": date}
        return discussion.executer(conn, [a], J8, midi, lambda d: [])

    assert dire("MA10", "1h30") == ["✓ Révision notée : MA10, samedi 7 mars, 1 h 30."]
    assert dire("MA10", "1h30") == []
    assert dire("ZZ99", "1h")[0].startswith("✗ Révision « ZZ99 » : UV inconnue")
    assert dire("MA10", "")[0].startswith("✗ Révision « MA10 » : durée manquante")
    assert dire("MA10", "0") == ["✓ Révision effacée : MA10, samedi 7 mars."]


# ─── Couvre-feu ───────────────────────────────────────────────────────────────


def test_aucune_revision_apres_le_couvre_feu(conn):
    revisions.creer_taches_du_jour(conn, J7, PLANS)
    repo.inserer_tache(conn, None, "Projet ~1h", 3, None)
    occupe = [{"debut": "2026-03-07T08:00", "fin": "2026-03-07T18:00", "titre": "Travail"}]

    def plan():
        return [
            (s["debut"], s["fin"], s["titre"])
            for s in pl.planifier(conn, J7, dt.datetime(2026, 3, 7, 7, 0), occupe)
        ]

    sessions = plan()
    # 50 min avant le repas : 1 h devient 35 min + 25 min, la suite avant 20 h 30
    assert sessions[0] == ("18:10", "18:45", "MA10 · Fiche (1 h)")
    assert ("20:00", "20:25", "MA10 · Fiche (1 h)") in sessions
    assert all(f <= "20:30" for _, f, t in sessions if "·" in t)
    assert any(f > "20:30" for _, f, t in sessions if t.startswith("Projet"))
    regles.regler(conn, "couvre_feu", "19h")
    assert all(f <= "19:00" for _, f, t in plan() if "·" in t)


def test_l_examen_bloque_le_plan_et_la_revision_passe_avant(conn):
    revisions.creer_taches_du_jour(conn, J7, PLANS)  # MA10 (1 h), démarche MA10, anglais
    conn.execute(
        "INSERT INTO taches (titre, genre, date_echeance) VALUES ('Final MA10 10h', 'examen', ?)",
        (J7.isoformat(),),
    )
    repo.inserer_tache(conn, None, "Projet ~3h", 3, None)

    def plan(maintenant):
        return pl.planifier(conn, J7, maintenant, [])

    sessions = plan(dt.datetime(2026, 3, 7, 7, 0))
    assert all(s["fin"] <= "09:50" or s["debut"] >= "12:10" for s in sessions)
    ma10 = [s for s in sessions if s["titre"].startswith("MA10")]
    assert ma10 and all(s["fin"] <= "09:50" for s in ma10)
    # Plan refait pendant l'examen : aucune révision de cette UV ensuite
    conn.execute("DELETE FROM plan_creneaux")
    sessions = plan(dt.datetime(2026, 3, 7, 10, 5))
    assert sessions and not [s for s in sessions if s["titre"].startswith("MA10")]


def test_matin_d_examen_seulement_si_la_revision_ne_tient_pas_ensuite(conn):
    regles.regler(conn, "debut_plan", "12h")
    revisions.creer_taches_du_jour(conn, J7, PLANS)  # MA10 : 1 h et 15 min, puis 15 min d'anglais
    repo.inserer_tache(conn, None, "Projet ~3h", 3, None)
    examen = conn.execute(
        "INSERT INTO taches (titre, genre, date_echeance) VALUES ('Final MA10 14h', 'examen', ?)",
        (J7.isoformat(),),
    ).lastrowid

    def matin():
        sessions = pl.planifier(conn, J7, dt.datetime(2026, 3, 7, 6, 0), [])
        assert all(s["debut"] >= "08:00" for s in sessions)
        for a, b in zip(sessions, sessions[1:], strict=False):
            assert a["fin"] <= b["debut"]
        return [s for s in sessions if s["debut"] < "12:00"], sessions

    tot, sessions = matin()
    assert tot and all(s["titre"].startswith("MA10") for s in tot)
    ma10 = [s for s in sessions if s["titre"].startswith("MA10 · Fiche")]
    duree = sum(pl._min(s["fin"]) - pl._min(s["debut"]) for s in ma10)
    assert duree == 60 and all(s["fin"] <= "13:50" for s in ma10)
    # Examen en fin de journée : tout tient l'après-midi, la matinée reste libre
    conn.execute("UPDATE taches SET titre = 'Final MA10 17h45' WHERE id = ?", (examen,))
    assert matin()[0] == []


def test_uv_sous_deux_codes(conn, tmp_path, monkeypatch):
    plan = {**_plan((7, "RE10"), (8, "MA10"), (10, "MA10")), "alias": {"RE10": "MA10"}}
    (tmp_path / "p.json").write_text(json.dumps(plan))
    monkeypatch.setenv("JARVIS_REVISIONS", str(tmp_path))
    lu = revisions.plans()["p"]
    assert calcul.prevu(lu) == {"MA10": 360}
    # Séance créée avant l'alias, et temps déclaré sous l'ancien code : comptés pour MA10
    tid = repo.inserer_tache(conn, None, "RE10 · Annale (2 h)", 2, J7.isoformat())
    conn.execute(
        "INSERT INTO revisions_taches (plan, element, tache_id, jour, uv, minutes) "
        "VALUES ('p', '2026-03-07+0', ?, '2026-03-07', 'RE10', 120)",
        (tid,),
    )
    repo.maj_statut_tache(conn, tid, True)
    assert revisions.noter(conn, "re10", J8, 60, J8)
    assert revisions.bilan(conn, "p", lu, J8).faits == {"MA10": 180}


def test_le_jour_de_l_examen_ses_revisions_passent_d_abord(conn):
    revisions.creer_taches_du_jour(conn, J8, PLANS)  # MA10 (1 h), anglais
    conn.execute(
        "INSERT INTO revisions_taches (plan, element, tache_id, jour, uv, minutes) "
        "VALUES ('p', 'x', ?, '2026-03-08', 'PH10', 60)",
        (repo.inserer_tache(conn, None, "PH10 · Relire (1 h)", 3, J8.isoformat()),),
    )
    conn.execute(
        "INSERT INTO taches (titre, genre, date_echeance) VALUES ('Final PH10 14h', 'examen', ?)",
        (J8.isoformat(),),
    )
    sessions = pl.planifier(conn, J8, dt.datetime(2026, 3, 8, 6, 0), [])
    assert sessions[0]["titre"] == "PH10 · Relire (1 h)"
