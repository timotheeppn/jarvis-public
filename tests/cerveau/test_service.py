"""Note du jour en base : idempotence, destination des tâches validées, annulation."""

from __future__ import annotations

import pytest

from src.cerveau import service

JOUR = "2026-12-04"


def _props(conn, **filtre):
    ps = service.etat_jour(conn, JOUR)["propositions"]
    return [p for p in ps if all(p[k] == v for k, v in filtre.items())]


def _une(conn, titre):
    (p,) = _props(conn, titre=titre)
    return p


def _compte(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


# ── Idempotence ────────────────────────────────────────────────────────────────


def test_reingerer_la_meme_note_ne_cree_rien(conn):
    service.ajouter(conn, JOUR, "TODO: a\n\n- [ ] b\n- [ ] c\n\nblabla")
    avant = (_compte(conn, "note_blocs"), _compte(conn, "propositions"))
    assert service.ingerer(conn, JOUR) == {"crees": 0, "retires": 0}
    service.ingerer(conn, JOUR)
    assert (_compte(conn, "note_blocs"), _compte(conn, "propositions")) == avant == (3, 4)


def test_le_texte_d_origine_est_garde_par_morceaux(conn):
    service.ajouter(conn, JOUR, "premier", "telephone")
    service.ajouter(conn, JOUR, "second", "pc")
    etat = service.etat_jour(conn, JOUR)
    assert etat["texte"] == "premier\n\nsecond"
    assert [(m["texte"], m["source"]) for m in etat["morceaux"]] == [
        ("premier", "telephone"),
        ("second", "pc"),
    ]


def test_un_bloc_modifie_est_retraite_sans_doublon(conn):
    service.ajouter(conn, JOUR, "- [ ] a\n- [ ] b")
    service.valider(conn, _une(conn, "a")["id"])
    # La note change (ex. analyse future, ou correction) : le bloc a une nouvelle empreinte.
    conn.execute(
        "UPDATE notes_jour SET texte = '- [ ] a\n- [ ] b\n- [ ] c' WHERE date_note = ?", (JOUR,)
    )
    assert service.ingerer(conn, JOUR) == {"crees": 1, "retires": 1}
    titres = sorted((p["titre"], p["statut"]) for p in _props(conn))
    # « a » déjà validée n'est pas reproposée ; « b » non traitée est reproposée une seule fois.
    assert titres == [("a", "validee"), ("b", "proposee"), ("c", "proposee")]
    statuts = [r[0] for r in conn.execute("SELECT statut FROM note_blocs ORDER BY id")]
    assert statuts == ["ignore", "traite"]


@pytest.mark.parametrize(
    ("texte", "source", "message"),
    [
        ("   ", "pc", "vide"),
        ("x", "montre", "Source inconnue"),
        ("x" * 20_001, "pc", "trop longue"),
    ],
)
def test_saisie_refusee(conn, texte, source, message):
    with pytest.raises(service.NoteInvalide, match=message):
        service.ajouter(conn, JOUR, texte, source)


# ── Destination des tâches ─────────────────────────────────────────────────────


def test_tache_generique_dans_taches(conn):
    service.ajouter(conn, JOUR, "- [ ] payer l'assurance demain !4 ~30m")
    p = _une(conn, "payer l'assurance")
    service.valider(conn, p["id"])
    p = _une(conn, "payer l'assurance")
    assert (p["statut"], p["destination_table"]) == ("validee", "taches")
    t = conn.execute("SELECT * FROM taches WHERE id = ?", (p["destination_id"],)).fetchone()
    assert (t["titre"], t["priorite"], t["date_echeance"], t["statut"], t["genre"]) == (
        "payer l'assurance",
        3,  # `taches` va de 1 à 3
        "2026-12-05",
        "todo",
        None,
    )
    assert "30 min" in t["description"]


def test_tache_faite_ecrite_faite(conn):
    service.ajouter(conn, JOUR, "- [x] courses")
    p = _une(conn, "courses")
    service.valider(conn, p["id"])
    t = conn.execute("SELECT statut, completed_at FROM taches WHERE titre = 'courses'").fetchone()
    assert t["statut"] == "fait" and t["completed_at"]


def test_tache_nlh_dans_la_todo_du_projet(conn):
    avant = conn.execute("SELECT MAX(ordre) FROM projet_todo WHERE projet = 'nlh'").fetchone()[0]
    service.ajouter(conn, JOUR, "TODO: photos des flacons +NLH")
    p = _une(conn, "photos des flacons")
    service.valider(conn, p["id"])
    p = _une(conn, "photos des flacons")
    assert p["destination_table"] == "projet_todo"
    r = conn.execute("SELECT * FROM projet_todo WHERE id = ?", (p["destination_id"],)).fetchone()
    assert (r["projet"], r["section"], r["ordre"], r["fait"]) == (
        "nlh",
        "Note du jour",
        avant + 1,
        0,
    )


def test_tache_d_un_autre_projet_par_son_nom(conn):
    pid = conn.execute("INSERT INTO projets (titre) VALUES ('Blog')").lastrowid
    service.ajouter(conn, JOUR, "TODO: premier article +blog\nTODO: truc +inconnu")
    service.valider(conn, _une(conn, "premier article")["id"])
    service.valider(conn, _une(conn, "truc")["id"])
    assert _une(conn, "premier article")["destination_table"] == "projet_todo"
    assert conn.execute(
        "SELECT projet FROM projet_todo WHERE libelle = 'premier article'"
    ).fetchone()[0] == str(pid)
    assert _une(conn, "truc")["destination_table"] == "taches"  # projet introuvable : tâche simple


def test_tache_etudes_datee_devient_un_devoir_rattache_au_cours(conn):
    cid = conn.execute(
        "INSERT INTO cours_ecole (semestre, code, intitule, en_cours) VALUES ('A26', 'MT90', 'Maths', 1)"
    ).lastrowid
    service.ajouter(conn, JOUR, "- [ ] TD 3 de MT90 @etudes vendredi\n- [ ] lire le poly @etudes")
    service.valider(conn, _une(conn, "TD 3 de MT90")["id"])
    service.valider(conn, _une(conn, "lire le poly")["id"])
    devoir = conn.execute(
        "SELECT genre, cours_id FROM taches WHERE titre = 'TD 3 de MT90'"
    ).fetchone()
    assert tuple(devoir) == ("devoir", cid)
    # sans date, pas un devoir (la page École exige une date de rendu)
    assert (
        conn.execute("SELECT genre FROM taches WHERE titre = 'lire le poly'").fetchone()[0] is None
    )


def test_decision_validee_reste_dans_propositions(conn):
    service.ajouter(conn, JOUR, "Décision: garder Dawn")
    nb = _compte(conn, "taches")
    service.valider(conn, _une(conn, "garder Dawn")["id"])
    p = _une(conn, "garder Dawn")
    assert (p["statut"], p["destination_table"]) == ("validee", None)
    assert _compte(conn, "taches") == nb


def test_inconnu_doit_etre_qualifie_avant_validation(conn):
    service.ajouter(conn, JOUR, "rappeler Paul demain")
    p = _une(conn, "rappeler Paul")
    with pytest.raises(service.ActionImpossible, match="type"):
        service.valider(conn, p["id"])
    service.valider(conn, p["id"], {"type": "tache", "priorite": 1})
    p = _une(conn, "rappeler Paul")
    assert (p["type"], p["priorite"], p["destination_table"]) == ("tache", 1, "taches")


def test_corrections_invalides(conn):
    service.ajouter(conn, JOUR, "TODO: x")
    pid = _une(conn, "x")["id"]
    for modifs in (
        {"type": "rêve"},
        {"axe": "lune"},
        {"echeance": "demain"},
        {"priorite": 7},
        {"titre": " "},
    ):
        with pytest.raises(service.NoteInvalide):
            service.valider(conn, pid, modifs)
    assert _une(conn, "x")["statut"] == "proposee"


def test_on_ne_traite_pas_deux_fois(conn):
    service.ajouter(conn, JOUR, "TODO: x")
    pid = _une(conn, "x")["id"]
    service.refuser(conn, pid)
    with pytest.raises(service.ActionImpossible, match="refusée"):
        service.valider(conn, pid)
    with pytest.raises(LookupError):
        service.valider(conn, 999_999)


# ── Annulation ─────────────────────────────────────────────────────────────────


def test_annuler_une_validation_supprime_la_ligne_et_restaure_la_proposition(conn):
    service.ajouter(conn, JOUR, "rappeler Paul")
    p = _une(conn, "rappeler Paul")
    nb = _compte(conn, "taches")
    action = service.valider(conn, p["id"], {"type": "tache", "titre": "Rappeler Paul"})
    assert _compte(conn, "taches") == nb + 1 and _une(conn, "Rappeler Paul")["action_id"] == action
    service.annuler(conn, action)
    assert _compte(conn, "taches") == nb
    p = _une(conn, "rappeler Paul")
    assert (p["type"], p["statut"], p["destination_id"], p["action_id"]) == (
        "inconnu",
        "proposee",
        None,
        None,
    )
    with pytest.raises(service.ActionImpossible, match="déjà annulée"):
        service.annuler(conn, action)


def test_annuler_une_validation_nlh(conn):
    service.ajouter(conn, JOUR, "TODO: stock +NLH")
    nb = _compte(conn, "projet_todo")
    action = service.valider(conn, _une(conn, "stock")["id"])
    service.annuler(conn, action)
    assert _compte(conn, "projet_todo") == nb


def test_annuler_un_refus_puis_valider(conn):
    service.ajouter(conn, JOUR, "TODO: x")
    pid = _une(conn, "x")["id"]
    refus = service.refuser(conn, pid)
    service.annuler(conn, refus)
    assert _une(conn, "x")["statut"] == "proposee"
    validation = service.valider(conn, pid)
    with pytest.raises(service.ActionImpossible, match="déjà annulée"):
        service.annuler(conn, refus)
    assert service.annuler(conn, validation) == pid
    with pytest.raises(LookupError):
        service.annuler(conn, 999_999)


# ── Devoirs, examens et objectifs ──────────────────────────────────────────────


def test_prefixes_devoir_et_examen_vont_sur_la_page_ecole(conn):
    cid = conn.execute(
        "INSERT INTO cours_ecole (semestre, code, intitule, en_cours) VALUES ('A26', 'AI03', 'IA', 1)"
    ).lastrowid
    service.ajouter(conn, JOUR, "Examen: partiel AI03 le 12/01\nDevoir: DM de MT90 vendredi")
    examen, devoir = _une(conn, "partiel AI03"), _une(conn, "DM de MT90")
    assert (examen["type"], examen["genre"], examen["axe"]) == ("tache", "examen", "etudes")
    assert devoir["genre"] == "devoir"
    service.valider(conn, examen["id"])
    service.valider(conn, devoir["id"])
    lignes = conn.execute(
        "SELECT titre, genre, cours_id, date_echeance FROM taches WHERE genre IS NOT NULL ORDER BY id"
    ).fetchall()
    assert [tuple(r) for r in lignes] == [
        ("partiel AI03", "examen", cid, "2027-01-12"),
        ("DM de MT90", "devoir", None, "2026-12-11"),
    ]


def test_liste_de_devoirs_et_date_obligatoire(conn):
    service.ajouter(conn, JOUR, "Devoirs :\n- rapport AI09 lundi\n- [ ] exposé")
    assert {p["titre"]: p["genre"] for p in _props(conn)} == {
        "rapport AI09": "devoir",
        "exposé": "devoir",
    }
    with pytest.raises(service.ActionImpossible, match="besoin d'une date"):
        service.valider(conn, _une(conn, "exposé")["id"])
    # une date ajoutée à la validation suffit
    service.valider(conn, _une(conn, "exposé")["id"], {"echeance": "2026-12-20"})
    assert conn.execute("SELECT genre FROM taches WHERE titre = 'exposé'").fetchone()[0] == "devoir"


def test_tache_rattachee_a_un_objectif_par_diese_ou_a_la_validation(conn):
    oid = conn.execute(
        "INSERT INTO objectifs (titre, pilier) VALUES ('Obtenir le permis', 'VIGUEUR')"
    ).lastrowid
    service.ajouter(
        conn, JOUR, "- [ ] code de la route #permis\n- [ ] réviser #inconnu\n- [ ] courses"
    )
    assert _une(conn, "code de la route")["objectif_id"] == oid
    assert _une(conn, "réviser #inconnu")["objectif_id"] is None  # introuvable : la marque reste
    service.valider(conn, _une(conn, "code de la route")["id"])
    service.valider(conn, _une(conn, "courses")["id"], {"objectif_id": oid})
    assert (
        conn.execute("SELECT COUNT(*) FROM taches WHERE objectif_id = ?", (oid,)).fetchone()[0] == 2
    )
    with pytest.raises(service.NoteInvalide, match="Objectif introuvable"):
        service.valider(conn, _une(conn, "réviser #inconnu")["id"], {"objectif_id": 9999})


# ── Rendez-vous ────────────────────────────────────────────────────────────────


def test_rendez_vous_valide_puis_annule(conn):
    service.ajouter(conn, JOUR, "rdv dentiste lundi 14h")
    p = _une(conn, "dentiste")
    action = service.valider(conn, p["id"], {"heure_fin": "15:30"})
    p = _une(conn, "dentiste")
    assert (p["statut"], p["destination_table"]) == ("validee", "rendez_vous")
    r = conn.execute("SELECT * FROM rendez_vous WHERE id = ?", (p["destination_id"],)).fetchone()
    assert (r["titre"], r["date"], r["heure_debut"], r["heure_fin"]) == (
        "dentiste",
        "2026-12-07",
        "14:00",
        "15:30",
    )
    service.annuler(conn, action)
    assert _compte(conn, "rendez_vous") == 0
    assert _une(conn, "dentiste")["statut"] == "proposee"


def test_heure_invalide_refusee(conn):
    service.ajouter(conn, JOUR, "rdv dentiste 14h")
    with pytest.raises(service.NoteInvalide):
        service.valider(conn, _une(conn, "dentiste")["id"], {"heure": "25:00"})
