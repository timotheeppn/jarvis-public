"""Discussion : actions demandées à Jarvis dans le chat, et historique Markdown du jour."""

from __future__ import annotations

import datetime as dt

from fastapi.testclient import TestClient

from src.cerveau import discussion, ia
from src.services import agenda as agenda_svc

JOUR = dt.date(2026, 12, 9)
MAINTENANT = dt.datetime(2026, 12, 9, 9, 30)


def _tache(conn, titre: str) -> None:
    conn.execute("INSERT INTO taches (titre, priorite, statut) VALUES (?, 1, 'todo')", (titre,))


def test_rdv_aujourdhui_refait_le_plan_autour(conn, monkeypatch):
    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    _tache(conn, "réviser AI38 ~8h")  # assez long pour remplir l'après-midi
    actions = [
        {
            "type": "rdv",
            "titre": "RDV médical",
            "date": "2026-12-09",
            "heure_debut": "16:00",
            "heure_fin": "",
        },
        {
            "type": "replanifier",
            "titre": "",
            "date": "2026-12-09",
            "heure_debut": "",
            "heure_fin": "",
        },
    ]
    comptes = discussion.executer(conn, actions, JOUR, MAINTENANT, lambda d: [])
    assert comptes[0] == "✓ Rendez-vous ajouté : RDV médical, aujourd'hui 16:00–17:00."
    assert comptes[1].startswith("✓ Plan d'aujourd'hui refait :")
    sessions = conn.execute(
        "SELECT debut, fin FROM plan_creneaux WHERE date = '2026-12-09' AND statut = 'prevu'"
    ).fetchall()
    assert sessions and all(f <= "16:00" or d >= "17:00" for d, f in sessions)

    # Renvoyée au tour suivant (Claude voit l'historique) : pas de doublon.
    discussion.executer(conn, actions[:1], JOUR, MAINTENANT, lambda d: [])
    assert conn.execute("SELECT count(*) FROM rendez_vous").fetchone()[0] == 1


def test_tache_et_actions_invalides(conn, monkeypatch):
    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    comptes = discussion.executer(
        conn,
        [
            {
                "type": "tache",
                "titre": "appeler le garage",
                "date": "2026-12-11",
                "heure_debut": "",
                "heure_fin": "",
            },
            {
                "type": "rdv",
                "titre": "",
                "date": "2026-12-09",
                "heure_debut": "16:00",
                "heure_fin": "",
            },
            {
                "type": "replanifier",
                "titre": "",
                "date": "2026-12-01",
                "heure_debut": "",
                "heure_fin": "",
            },
        ],
        JOUR,
        MAINTENANT,
        lambda d: [],
    )
    assert comptes == ["✓ Tâche ajoutée : appeler le garage, pour vendredi 11 décembre."]
    assert conn.execute("SELECT count(*) FROM rendez_vous").fetchone()[0] == 0


def test_historique_markdown_du_jour():
    discussion.noter(
        MAINTENANT, "j'ai un rdv à 16h", "C'est noté.\n\n✓ Rendez-vous ajouté.", ["note du 9 déc."]
    )
    discussion.noter(MAINTENANT.replace(hour=10), "et demain ?", "Rien.")
    texte = discussion.fichier_du_jour(JOUR).read_text(encoding="utf-8")
    assert texte.startswith("---\ndate: 2026-12-09\ntype: discussion-jarvis")
    assert texte.count("# Discussion avec Jarvis") == 1
    assert (
        "## 09:30\n\n**Moi** : j'ai un rdv à 16h\n\n**Jarvis** :\n> C'est noté.\n>\n> ✓ Rendez-vous ajouté."
        in texte
    )
    assert "*Sources : note du 9 déc.*" in texte and "## 10:30" in texte


def test_api_discuter_execute_et_note(db, conn, monkeypatch):
    from src.api.main import app
    from src.api.routes import commun

    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    monkeypatch.setattr(commun, "now_local", lambda: dt.datetime(2026, 12, 9, 9, 30))
    monkeypatch.setattr(ia, "programme", lambda: "/bin/claude-factice")
    monkeypatch.setattr(
        ia,
        "appeler",
        lambda *a, **k: {
            "reponse": "J'ajoute ton rendez-vous et je refais ton plan.",
            "sources": [],
            "actions": [
                {
                    "type": "rdv",
                    "titre": "RDV médical",
                    "date": "2026-12-09",
                    "heure_debut": "16:00",
                    "heure_fin": "17:00",
                },
                {
                    "type": "replanifier",
                    "titre": "",
                    "date": "2026-12-09",
                    "heure_debut": "",
                    "heure_fin": "",
                },
            ],
        },
    )
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    r = (
        TestClient(app)
        .post(
            "/api/v1/compagnon/discuter",
            headers={"Authorization": "Bearer secret"},
            json={"message": "j'ai un rdv médical aujourd'hui à 16h, mets à jour le planning"},
        )
        .json()
    )
    assert r["niveau"] == 2 and r["actions"][0].startswith("✓ Rendez-vous ajouté : RDV médical")
    assert "✓ Plan d'aujourd'hui refait" in r["reponse"]
    assert tuple(conn.execute("SELECT titre, heure_debut FROM rendez_vous").fetchone()) == (
        "RDV médical",
        "16:00",
    )
    assert "mets à jour le planning" in discussion.fichier_du_jour(JOUR).read_text(encoding="utf-8")


def _action(type_: str, **champs) -> dict:
    base = {"titre": "", "date": "", "heure_debut": "", "heure_fin": "", "champ": "", "valeur": ""}
    return {**base, "type": type_, **champs}


def test_mesure_ecrit_le_journal_et_recalcule_le_sommeil(conn, monkeypatch):
    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    actions = [
        _action("mesure", champ="coucher", valeur="02:00", date="2026-12-08"),
        _action("mesure", champ="lever", valeur="12h", date="2026-12-09"),
        _action("mesure", champ="lever", valeur="tard", date="2026-12-09"),  # illisible : ignorée
        _action("mesure", champ="taille", valeur="180", date="2026-12-09"),  # champ inconnu
    ]
    comptes = discussion.executer(conn, actions, JOUR, MAINTENANT, lambda d: [])
    assert comptes == [
        "✓ Journal de mardi 8 décembre : Coucher : 02:00.",
        "✓ Journal de aujourd'hui : Lever : 12:00.",
    ]
    ligne = conn.execute(
        "SELECT lever, sommeil_min FROM journal_quotidien WHERE date_entry = '2026-12-09'"
    ).fetchone()
    assert tuple(ligne) == ("12:00", 600)
    # renvoyée au tour suivant : rien de refait
    assert discussion.executer(conn, actions[1:2], JOUR, MAINTENANT, lambda d: []) == []


def test_valider_note_valide_ce_qui_peut_l_etre(conn, monkeypatch):
    from src.cerveau import service

    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    monkeypatch.setattr(ia, "programme", lambda: None)  # tri sans Claude
    service.ajouter(conn, "2026-12-09", "- [ ] appeler le garage\n\nil a fait beau")
    comptes = discussion.executer(
        conn, [_action("valider_note", date="2026-12-09")], JOUR, MAINTENANT, lambda d: []
    )
    assert comptes == [
        "✓ Note de aujourd'hui : 1 proposition(s) validée(s), 1 à retoucher sur la page Note."
    ]
    assert (
        conn.execute("SELECT count(*) FROM taches WHERE titre = 'appeler le garage'").fetchone()[0]
        == 1
    )
    comptes = discussion.executer(
        conn, [_action("valider_note", date="2026-12-10")], JOUR, MAINTENANT, lambda d: []
    )
    assert comptes == ["Rien à valider dans la note de demain."]


def test_api_discuter_remplit_la_note_du_jour_sans_doublon(db, conn, monkeypatch):
    """« Je me suis levé à midi et j'ai compris les graphes » : le lever va dans le journal
    (action), la phrase dans la note du jour ; le tri de la note ne repropose pas le lever."""
    from src.api.main import app
    from src.api.routes import commun
    from src.cerveau import service

    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    monkeypatch.setattr(commun, "now_local", lambda: dt.datetime(2026, 12, 9, 13, 0))
    monkeypatch.setattr(ia, "programme", lambda: "/bin/claude-factice")
    monkeypatch.setattr(
        ia,
        "appeler",
        lambda *a, **k: {
            "reponse": "Noté, bon réveil !",
            "sources": [],
            "a_noter": "Je me suis levé à midi et j'ai compris les graphes.",
            "actions": [
                {
                    "type": "mesure",
                    "titre": "",
                    "date": "2026-12-09",
                    "heure_debut": "",
                    "heure_fin": "",
                    "champ": "lever",
                    "valeur": "12:00",
                },
            ],
        },
    )

    def tri(texte):  # Claude trie le bloc ajouté : le lever (déjà fait) et une chose apprise
        bloc = next(
            int(x.split()[1].rstrip("]")) for x in texte.splitlines() if x.startswith("[bloc ")
        )
        return {
            "blocs": [
                {
                    "id": bloc,
                    "propositions": [
                        {
                            "type": "mesure",
                            "titre": "lever",
                            "champ": "lever",
                            "valeur": "12:00",
                            "echeance": "2026-12-09",
                        },
                        {"type": "appris", "titre": "Les graphes"},
                    ],
                }
            ]
        }

    monkeypatch.setattr(ia, "lancer", tri)
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    r = (
        TestClient(app)
        .post(
            "/api/v1/compagnon/discuter",
            headers={"Authorization": "Bearer secret"},
            json={
                "message": "je me suis levé à midi, j'ai compris les graphes",
                "source": "telephone",
            },
        )
        .json()
    )
    assert r["actions"] == [
        "✓ Journal de aujourd'hui : Lever : 12:00.",
        "✓ Ajouté à ta note du jour.",
    ]
    note = conn.execute("SELECT texte, source FROM notes_jour").fetchone()
    assert tuple(note) == (
        "Dit à Jarvis : Je me suis levé à midi et j'ai compris les graphes.",
        "telephone",
    )
    restantes = [p["titre"] for p in service.etat_jour(conn, "2026-12-09")["propositions"]]
    assert restantes == ["Les graphes"]


def test_une_question_ne_va_pas_dans_la_note(db, conn, monkeypatch):
    from src.api.main import app

    monkeypatch.setattr(ia, "programme", lambda: "/bin/claude-factice")
    monkeypatch.setattr(
        ia,
        "appeler",
        lambda *a, **k: {"reponse": "Rien demain.", "sources": [], "actions": [], "a_noter": ""},
    )
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    TestClient(app).post(
        "/api/v1/compagnon/discuter",
        headers={"Authorization": "Bearer secret"},
        json={"message": "qu'est-ce que j'ai demain ?"},
    )
    assert conn.execute("SELECT count(*) FROM notes_jour").fetchone()[0] == 0


def test_tache_renvoyee_avec_une_date_change_son_echeance(conn, monkeypatch):
    """« ajoute 2 tâches » puis « fais-le pour demain » : Claude renvoie les mêmes tâches datées."""
    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    sans_date = [_action("tache", titre="appeler le garage"), _action("tache", titre="payer EDF")]
    discussion.executer(conn, sans_date, JOUR, MAINTENANT, lambda d: [])
    datees = [{**a, "date": "2026-12-10"} for a in sans_date]
    comptes = discussion.executer(conn, datees, JOUR, MAINTENANT, lambda d: [])
    assert comptes == [
        "✓ Tâche déplacée : appeler le garage, pour demain.",
        "✓ Tâche déplacée : payer EDF, pour demain.",
    ]
    assert conn.execute("SELECT count(*) FROM taches").fetchone()[0] == 2
    assert discussion.executer(conn, datees, JOUR, MAINTENANT, lambda d: []) == []


def test_modifier_tache_par_son_id(conn, monkeypatch):
    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    _tache(conn, "réviser AI05")
    _tache(conn, "ranger")
    a, b = (r[0] for r in conn.execute("SELECT id FROM taches ORDER BY id"))
    comptes = discussion.executer(
        conn,
        [
            _action("modifier_tache", id=f"#{a}", date="2026-12-14"),
            _action("modifier_tache", id=str(b), valeur="fait"),
            _action("modifier_tache", id="999", date="2026-12-14"),
            _action("modifier_tache", id=str(a), date="lundi"),
        ],
        JOUR,
        MAINTENANT,
        lambda d: [],
    )
    assert comptes == [
        "✓ Tâche déplacée : réviser AI05, pour lundi 14 décembre.",
        "✓ Tâche cochée : ranger.",
        "✗ Tâche à modifier introuvable : rien n'a changé.",
        "✗ Nouvelle date illisible pour « réviser AI05 » : rien n'a changé.",
    ]
    assert conn.execute("SELECT date_echeance FROM taches WHERE id = ?", (a,)).fetchone()[0] == (
        "2026-12-14"
    )


def test_claude_voit_l_id_des_taches(conn):
    from src.cerveau import question

    _tache(conn, "réviser AI05")
    tid = conn.execute("SELECT id FROM taches").fetchone()[0]
    assert f"- #{tid} P1 réviser AI05" in question.etat_du_moment(conn, JOUR)


def _rdv(conn, titre: str, date: str, debut: str | None, fin: str | None) -> int:
    return conn.execute(
        "INSERT INTO rendez_vous (titre, date, heure_debut, heure_fin) VALUES (?, ?, ?, ?)",
        (titre, date, debut, fin),
    ).lastrowid


def test_modifier_rdv_garde_la_duree_et_refait_les_plans(conn, monkeypatch):
    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    rid = _rdv(conn, "Dentiste", "2026-12-10", "10:00", "10:30")
    conn.execute(
        "INSERT INTO plan_creneaux (tache_id, date, debut, fin, titre, statut) "
        "VALUES (0, '2026-12-10', '14:00', '15:00', 'x', 'prevu')"
    )
    comptes = discussion.executer(
        conn,
        [_action("modifier_rdv", id=str(rid), date="2026-12-10", heure_debut="17:00")],
        JOUR,
        MAINTENANT,
        lambda d: [],
    )
    assert comptes[0] == "✓ Rendez-vous déplacé : Dentiste, demain 17:00–17:30."
    assert comptes[1].startswith("✓ Plan de demain refait")
    assert tuple(conn.execute("SELECT heure_debut, heure_fin FROM rendez_vous").fetchone()) == (
        "17:00",
        "17:30",
    )


def test_modifier_rdv_annule_introuvable_et_inchange(conn, monkeypatch):
    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    rid = _rdv(conn, "Kiné", "2026-12-11", "09:00", "10:00")
    comptes = discussion.executer(
        conn,
        [
            _action("modifier_rdv", id=str(rid), date="2026-12-11", heure_debut="09:00"),
            _action("modifier_rdv", id="999", date="2026-12-11"),
            _action("modifier_rdv", id=str(rid), valeur="annule"),
        ],
        JOUR,
        MAINTENANT,
        lambda d: [],
    )
    assert comptes == [
        "✗ Rendez-vous « Kiné » : rien à changer, il est déjà à cet horaire.",
        "✗ Rendez-vous à modifier introuvable : rien n'a changé.",
        "✓ Rendez-vous supprimé : Kiné, vendredi 11 décembre.",
    ]
    assert conn.execute("SELECT count(*) FROM rendez_vous").fetchone()[0] == 0


def test_jarvis_se_connait(conn, monkeypatch, tmp_path):
    from src.services import systeme

    # Un audit fictif : le vrai (docs/AUDIT-*.md) n'est pas dans toutes les copies du dépôt
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/AUDIT-2026-01-01.md").write_text(
        "# Audit\n\n## 7. Plan d'action\n\n**Lot 3**\n1. [ ] Sauvegarde hors machine\n"
    )
    monkeypatch.setattr(systeme, "RACINE", tmp_path)
    monkeypatch.setattr(systeme, "_historique_git", lambda: ["abc1234 2026-12-17 fix: truc"])
    fiche = systeme.pour_claude(conn)
    assert "Version qui tourne : commit abc1234 2026-12-17 fix: truc" in fiche
    assert "Base : schéma" in fiche and "Plan de l'audit" in fiche and "Lot 3" in fiche
    (tmp_path / "docs/AUDIT-2026-01-01.md").unlink()  # sans audit : pas de plan, le reste oui
    fiche = systeme.pour_claude(conn)
    assert "Plan de l'audit" not in fiche and "Base : schéma" in fiche


def test_changer_un_cours_de_salle_puis_le_retablir(conn, monkeypatch, tmp_path):
    from src.services import emploi_du_temps as edt

    monkeypatch.setattr(agenda_svc, "signaler", lambda: None)
    monkeypatch.setenv("JARVIS_EDT", str(tmp_path))
    (tmp_path / "edt.ics").write_text(
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:td\nSUMMARY:AI05 (TD/TP)\nLOCATION:FA106\n"
        "DTSTART;TZID=Europe/Paris:20261210T140000\nDTEND;TZID=Europe/Paris:20261210T160000\n"
        "END:VEVENT\nEND:VCALENDAR\n"
    )
    salle = {"type": "modifier_cours", "id": "[2026-12-10 14:00]", "champ": "FB110"}
    assert discussion.executer(conn, [salle], JOUR, MAINTENANT, lambda d: []) == [
        "✓ Cours changé de salle : AI05 (TD/TP), demain 14:00–16:00, salle FB110."
    ]
    (c,) = edt.evenements_du_jour(dt.date(2026, 12, 10), conn)
    assert (c["lieu"], c["modifie"]) == ("FB110", True)
    assert "[2026-12-10 14:00] AI05 (TD/TP) jusqu'à 16:00, FB110 (déplacé, prévu le " in "\n".join(
        discussion.agenda_modifiable(conn, JOUR)
    )
    retablir = {"type": "modifier_cours", "id": "2026-12-10 14:00", "valeur": "retablir"}
    assert discussion.executer(conn, [retablir], JOUR, MAINTENANT, lambda d: []) == [
        "✓ Cours rétabli : AI05 (TD/TP), demain 14:00."
    ]
    assert edt.evenements_du_jour(dt.date(2026, 12, 10), conn)[0]["lieu"] == "FA106"
    absent = {"type": "modifier_cours", "id": "2026-12-11 08:00", "valeur": "annule"}
    assert discussion.executer(conn, [absent], JOUR, MAINTENANT, lambda d: [])[0].startswith("✗")


def _projets(conn) -> list[tuple]:
    return [
        tuple(r)
        for r in conn.execute(
            "SELECT nom, cible_centimes, date_cible, description FROM epargne_projets ORDER BY id"
        )
    ]


def test_projets_financiers_crees_puis_modifies(conn):
    """« ajoute un projet financier ordinateur portable… 300 euros », puis « plutôt 350 »."""
    actions = [
        _action(
            "projet_financier",
            titre="Ordinateur portable",
            valeur="300",
            champ="16 Go, bon écran",
        ),
        _action(
            "projet_financier",
            titre="Voyage",
            valeur="200 €",
            date="2027-06-15",
            champ="train et hôtel",
        ),
    ]
    assert discussion.executer(conn, actions, JOUR, MAINTENANT, lambda d: []) == [
        "✓ Projet financier ajouté : Ordinateur portable, 300 € (16 Go, bon écran). Page Finances.",
        "✓ Projet financier ajouté : Voyage, 200 €, pour mardi 15 juin 2027 "
        "(train et hôtel). Page Finances.",
    ]
    assert _projets(conn) == [
        ("Ordinateur portable", 30000, None, "16 Go, bon écran"),
        ("Voyage", 20000, "2027-06-15", "train et hôtel"),
    ]
    # renvoyés au tour suivant : ni doublon, ni compte rendu
    assert discussion.executer(conn, actions, JOUR, MAINTENANT, lambda d: []) == []
    # par le nom (casse et accents compris) ou par l'id : seul ce qui est dit change
    a, b = (r[0] for r in conn.execute("SELECT id FROM epargne_projets ORDER BY id"))
    suite = [
        _action("projet_financier", titre="ORDINATEUR PORTABLE", valeur="1 350,50 euros"),
        _action("projet_financier", id=f"#{b}", titre="Voyage à Lisbonne", date="2027-06-20"),
    ]
    comptes = discussion.executer(conn, suite, JOUR, MAINTENANT, lambda d: [])
    assert comptes[0].startswith(
        "✓ Projet financier modifié : Ordinateur portable, 1\u202f350,50 €"
    )
    assert comptes[1].startswith(
        "✓ Projet financier modifié : Voyage à Lisbonne, 200 €, pour dimanche 20"
    )
    assert _projets(conn) == [
        ("Ordinateur portable", 135050, None, "16 Go, bon écran"),
        ("Voyage à Lisbonne", 20000, "2027-06-20", "train et hôtel"),
    ]


def test_projet_financier_impossible_le_dit(conn):
    refus = [
        _action("projet_financier", titre="Moto"),
        _action("projet_financier", titre="Moto", valeur="beaucoup"),
        _action("projet_financier", titre="Moto", valeur="0"),
        _action("projet_financier", titre="Moto", valeur="-50"),
        _action("projet_financier", titre="Moto", valeur="3000", date="2027-02-30"),
        _action("projet_financier", titre="M" * 61, valeur="3000"),
        _action("projet_financier", valeur="3000"),
        _action("projet_financier", id="999", valeur="3000"),
        _action("projet_financier", id="abc", valeur="3000"),
    ]
    comptes = discussion.executer(conn, refus, JOUR, MAINTENANT, lambda d: [])
    assert len(comptes) == len(refus) and all(
        c.startswith("✗ Projet financier") and c.endswith("Rien n'a changé.") for c in comptes
    )
    assert "il me faut un montant" in comptes[0]
    assert _projets(conn) == []


def test_claude_voit_les_projets_financiers(conn):
    from src.cerveau import question

    discussion.executer(
        conn,
        [_action("projet_financier", titre="Voyage", valeur="200", date="2027-06-15")],
        JOUR,
        MAINTENANT,
        lambda d: [],
    )
    pid = conn.execute("SELECT id FROM epargne_projets").fetchone()[0]
    assert f"- #{pid} Voyage : 200 €, pour le 2027-06-15" in question.etat_du_moment(conn, JOUR)


def _soldes(conn) -> dict[str, int]:
    return dict(conn.execute("SELECT nom, solde_centimes FROM epargne_livrets").fetchall())


def _dire(conn, message: str, *actions: dict) -> list[str]:
    return discussion.executer(conn, list(actions), JOUR, MAINTENANT, lambda d: [], message)


def _livret(titre: str, operation: str, valeur: str) -> dict:
    return _action("livret", titre=titre, champ=operation, valeur=valeur)


def test_virement_vers_un_livret(conn):
    solde = _livret("Livret A", "solde", "2500")
    assert _dire(conn, "j'ai 2 500 € sur mon livret A", solde) == [
        "✓ Livret A : 2\u202f500 €. Page Finances."
    ]
    ajout = _livret("livret a", "ajout", "150")
    assert _dire(conn, "j'ai viré 150 euros vers mon livret A", ajout) == [
        "✓ Livret A : 2\u202f650 € (avant : 2\u202f500 €). Page Finances."
    ]
    # Claude relit l'échange d'avant et renvoie l'ajout : il ne compte pas une deuxième fois
    for message in ("merci !", "et demain, j'ai quoi à 15 h ?", ""):
        assert _dire(conn, message, ajout)[0].startswith("✗ Livret")
    assert _soldes(conn) == {"Livret A": 265000}


def test_virement_entre_deux_livrets_et_refus(conn):
    conn.execute(
        "INSERT INTO epargne_livrets (nom, solde_centimes, maj_le) "
        "VALUES ('Livret A', 100000, '2026-12-01'), ('LDDS Banque', 0, '2026-12-01')"
    )
    message = "passe 1 200,50 € puis 80 € de mon livret A à mon LDD, et 80 sur mon PEL"
    comptes = _dire(
        conn,
        message,
        _livret("Livret A", "retrait", "1200.50"),  # plus que le solde
        _livret("Livret A", "retrait", "80"),
        _livret("LDD", "ajout", "80"),
        _livret("PEL", "ajout", "80"),  # solde inconnu
        _livret("Livret A", "doubler", "80"),
        _livret("", "ajout", "80"),
        _livret("Livret A", "ajout", "0"),
    )
    assert [c[0] for c in comptes] == ["✗", "✓", "✓", "✗", "✗", "✗", "✗"]
    assert "il n'y a que 1\u202f000 €" in comptes[0] and "dis-moi d'abord son solde" in comptes[3]
    assert _soldes(conn) == {"Livret A": 92000, "LDDS Banque": 8000}


def test_relever_les_comptes_depuis_la_discussion(conn, monkeypatch):
    from src.services import banque

    relever = _action("relever_comptes")
    assert _dire(conn, "actualise mes comptes", relever)[0].startswith("✗ Comptes : aucune banque")
    monkeypatch.setattr(banque, "relever_bientot", lambda *a: "lancee")
    solde = _livret("Livret A", "solde", "10")
    comptes = _dire(conn, "j'ai 10 € sur mon livret A, actualise tout", solde, relever)
    assert len(comptes) == 2 and comptes[1].startswith("✓ Je relis tes comptes")


def test_claude_voit_le_nom_des_livrets_pas_leur_solde(conn):
    from src.cerveau import question

    _dire(conn, "987 €", _livret("Livret A", "solde", "987"))
    etat = question.etat_du_moment(conn, JOUR)
    assert "Livrets (soldes sur la page Finances) : Livret A" in etat and "987" not in etat
