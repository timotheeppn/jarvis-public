"""Automatisations : routines (dont rappels de l'iPhone), méthodes apprises, demandes."""

from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.cerveau import automate, discussion, ia, question
from src.database.connection import db_session
from src.repositories import automatisations as depot
from src.services import agenda, apprentissage, rappels, routines
from tests.test_agenda import FauxDepot

MERCREDI = dt.datetime(2026, 12, 9, 12)
H = {"Authorization": "Bearer jeton-test"}
RAPPEL = {"type": "rappel", "texte": "Bouger", "dans_jours": 0}


@pytest.fixture(autouse=True)
def _sans_agenda(monkeypatch):
    monkeypatch.setattr(agenda, "depot_configure", lambda *a: None)
    rappels._ecrits.clear()


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("DYNASTASIS_API_TOKEN", "jeton-test")
    monkeypatch.setenv("JARVIS_API_TOKEN", "jeton-test")
    monkeypatch.setattr(commun, "now_local", lambda: MERCREDI)
    return TestClient(app)


def _dire(conn, type_: str, **champs) -> list[str]:
    vide = dict.fromkeys(("id", "titre", "date", "heure_debut", "heure_fin", "champ", "valeur"), "")
    action = {"type": type_, **vide, **champs}
    return discussion.executer(conn, [action], MERCREDI.date(), MERCREDI, lambda d: [])


def _creer(conn, quand=MERCREDI, **champs) -> dict:
    base = {"nom": "Sport", "heure": "18:00", "jours": "tous", "etapes": [RAPPEL]}
    return routines.enregistrer(conn, {**base, **champs}, quand)[0]


def _notifications() -> list[tuple]:
    with db_session() as conn:
        return [tuple(r) for r in conn.execute("SELECT titre, texte FROM notifications")]


# ─── Routines : saisie et calendrier ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        ("Dimanche", ("6", None)),
        ("lundi, jeudi et lundi", ("03", None)),
        ("tous", ("0123456", None)),
        ("semaine", ("01234", None)),
        ("weekend", ("56", None)),
        ("mois 31", ("", 31)),
    ],
)
def test_jours_lus(texte, attendu):
    assert routines.lire_jours(texte) == attendu


@pytest.mark.parametrize("texte", ["", "bientôt", "dimanche prochain", "mois 0", "mois 32"])
def test_jours_refuses(texte):
    with pytest.raises(routines.RoutineInvalide):
        routines.lire_jours(texte)


@pytest.mark.parametrize(
    "etapes",
    [
        [],
        [{"type": "commande", "texte": "rm"}],
        [{"type": "tache", "texte": " "}],
        [{"type": "tache", "texte": "x", "dans_jours": 61}],
        [{"type": "rappel", "texte": "x" * 301}],
        [RAPPEL] * 6,
    ],
)
def test_etapes_refusees(etapes):
    with pytest.raises(routines.RoutineInvalide):
        routines.lire_etapes(etapes)


def test_heure_due_une_fois_par_jour(conn):
    r = _creer(conn, jours="mercredi")
    assert not routines.due(r, MERCREDI)
    assert routines.due(r, MERCREDI.replace(hour=18))
    assert routines.due(r, MERCREDI.replace(hour=23))  # PC allumé plus tard : rattrapée
    assert not routines.due(r, MERCREDI.replace(hour=18) + dt.timedelta(days=1))  # pas le lendemain
    assert depot.prendre(conn, r["id"], "2026-12-09")
    assert not depot.prendre(conn, r["id"], "2026-12-09")


def test_dernier_jour_du_mois(conn):
    r = _creer(conn, jours="mois 31")
    assert routines.due(r, dt.datetime(2027, 2, 28, 19))
    assert not routines.due(r, dt.datetime(2027, 3, 30, 19))
    assert routines.en_clair(r)["quand"] == "le dernier jour du mois à 18:00"


def test_creee_apres_l_heure_attend_la_prochaine_fois(conn):
    r = _creer(conn, heure="08:00")
    assert not routines.due(r, MERCREDI)
    assert routines.due(r, MERCREDI + dt.timedelta(days=1))


def test_conditions(conn):
    jour = MERCREDI.date()
    assert routines.condition_remplie(conn, "pas_de_sport", jour)
    assert not routines.condition_remplie(conn, "taches_en_retard", jour)
    conn.execute(
        "INSERT INTO journal_seances (date_entry, categorie) VALUES ('2026-12-09', 'Salle')"
    )
    conn.execute(
        "INSERT INTO taches (titre, priorite, date_echeance) VALUES ('X', 2, '2026-12-08')"
    )
    assert not routines.condition_remplie(conn, "pas_de_sport", jour)
    assert routines.condition_remplie(conn, "taches_en_retard", jour)


# ─── Routines : passage ──────────────────────────────────────────────────────


def test_routine_lancee_une_seule_fois(db):
    with db_session() as conn:
        _creer(
            conn, nom="Revue", etapes=[{"type": "tache", "texte": "Revue", "dans_jours": 2}, RAPPEL]
        )
    soir = MERCREDI.replace(hour=18, minute=1)
    assert automate.lancer_dues(MERCREDI) == 0
    assert automate.lancer_dues(soir) == 1
    assert automate.lancer_dues(soir) == 0
    with db_session() as conn:
        taches = [tuple(r) for r in conn.execute("SELECT titre, date_echeance FROM taches")]
        compte = depot.liste(conn, "routines")[0]["dernier_compte"]
    assert taches == [("Revue", "2026-12-11")]
    assert _notifications() == [("Bouger", "Routine « Revue »")]
    assert "Rappel envoyé" in compte


def test_condition_non_remplie(db):
    with db_session() as conn:
        _creer(conn, condition="taches_en_retard")
    assert automate.lancer_dues(MERCREDI.replace(hour=19)) == 1
    assert _notifications() == []


def test_demander_n_execute_aucune_action_et_une_panne_ne_bloque_pas(db, monkeypatch):
    demande = {"type": "demander", "texte": "Mes priorités ?"}
    with db_session() as conn:
        r = _creer(conn, etapes=[demande, RAPPEL])
    action = {"type": "tache", "titre": "Piège"}
    monkeypatch.setattr(
        question, "repondre", lambda *a, **k: {"reponse": "Dors.", "actions": [action]}
    )
    automate.lancer(r["id"], MERCREDI, a_la_main=True)
    assert _notifications() == [("Sport", "Dors."), ("Bouger", "Routine « Sport »")]
    with db_session() as conn:
        assert conn.execute("SELECT COUNT(*) FROM taches").fetchone()[0] == 0
        assert depot.liste(conn, "routines")[0]["derniere_le"] is None  # un essai ne compte pas

    def panne(*a, **k):
        raise ia.IAIndisponible("coupé")

    monkeypatch.setattr(question, "repondre", panne)
    compte = automate.lancer(r["id"], MERCREDI, a_la_main=True)
    assert "Claude n'a pas répondu" in compte and "Rappel envoyé" in compte


# ─── Rappels dans l'app Rappels ──────────────────────────────────────────────


def _utc(heure: int, jour: int = 9) -> dt.datetime:
    return dt.datetime(2026, 12, jour, heure, tzinfo=dt.UTC)  # Paris : une heure de plus


def test_rappel_pose_a_l_avance_puis_retire(conn):
    liste = FauxDepot()
    r = _creer(conn, condition="pas_de_sport")
    nom = rappels.href(r["id"], 0, MERCREDI.date())
    assert rappels.preparer(conn, liste, _utc(11)) == 1
    assert "TRIGGER;VALUE=DATE-TIME:20261209T170000Z" in liste.lire(nom)
    assert rappels.preparer(conn, liste, _utc(11)) == 0
    assert not agenda.synchroniser(conn, liste, _utc(11))["creees_dans_jarvis"]

    # Autre heure : réécrit. Sport noté avant l'heure : retiré.
    routines.enregistrer(conn, {"heure": "19:00"}, MERCREDI, r["id"])
    assert rappels.preparer(conn, liste, _utc(11)) == 1
    assert "T180000Z" in liste.lire(nom)
    conn.execute(
        "INSERT INTO journal_seances (date_entry, categorie) VALUES ('2026-12-09', 'Salle')"
    )
    assert rappels.preparer(conn, liste, _utc(12)) == 1
    assert liste.items == {}


def test_rappel_garde_apres_l_heure_puis_efface(conn):
    liste = FauxDepot()
    r = _creer(conn, jours="mercredi")
    rappels.preparer(conn, liste, _utc(11))
    depot.prendre(conn, r["id"], "2026-12-09")
    assert rappels.preparer(conn, liste, _utc(18)) == 0 and len(liste.items) == 1
    assert rappels.preparer(conn, liste, _utc(11, 10)) == 0 and len(liste.items) == 1
    assert rappels.preparer(conn, liste, _utc(11, 11)) == 1 and liste.items == {}


def test_rappel_coche_ou_supprime_pas_recree(conn):
    liste = FauxDepot()
    r = _creer(conn)
    nom = rappels.href(r["id"], 0, MERCREDI.date())
    rappels.preparer(conn, liste, _utc(11))
    liste.modifier_sur_iphone(nom, fait=True)
    rappels._ecrits.clear()  # Jarvis relancé
    assert rappels.preparer(conn, liste, _utc(12)) == 0
    del liste.items[nom]
    assert rappels.preparer(conn, liste, _utc(12)) == 0


def test_envoyer_par_l_agenda_sans_doublon(db, monkeypatch):
    liste = FauxDepot()
    liste.liste = lambda _: liste
    monkeypatch.setattr(agenda, "depot_configure", lambda *a: liste)
    with db_session() as conn:
        r = _creer(conn)
        rappels.preparer(conn, liste, _utc(11))
    automate.lancer(r["id"], MERCREDI.replace(hour=18))
    assert len(liste.items) == 1  # déjà posé à l'avance
    automate.lancer(r["id"], MERCREDI, a_la_main=True)
    assert len(liste.items) == 2 and _notifications() == []
    direct = next(n for n in liste.items if "direct" in n)
    assert "20261209T111500Z" in liste.lire(direct)  # un quart d'heure plus tard

    def panne(*a, **k):
        raise OSError("serveur éteint")

    liste.ecrire = panne
    automate.lancer(r["id"], MERCREDI, a_la_main=True)
    assert len(_notifications()) == 1


# ─── Discussion ──────────────────────────────────────────────────────────────


def test_routine_depuis_la_discussion(conn):
    champs = {"titre": "Revue", "heure_debut": "18:00", "champ": "dimanche", "valeur": "toujours"}
    etapes = [{"type": "tache", "texte": "Revue", "dans_jours": 0}]
    compte = _dire(conn, "enregistrer_routine", **champs, etapes=etapes)[0]
    assert (
        compte == "✓ Routine créée : Revue, chaque dimanche à 18:00 : ajouter la tâche « Revue »."
    )
    assert _dire(conn, "enregistrer_routine", **champs, etapes=etapes) == []  # redite : rien
    ref = str(depot.liste(conn, "routines")[0]["id"])
    assert "#" + ref in "\n".join(routines.pour_claude(conn))
    compte = _dire(conn, "enregistrer_routine", id="#" + ref, heure_debut="19:30", etapes=[])[0]
    assert "modifiée" in compte and "19:30" in compte and "ajouter la tâche" in compte
    assert _dire(conn, "gerer_routine", id=ref, valeur="pause") == ["✓ Routine en pause : Revue."]
    assert _dire(conn, "gerer_routine", id=ref, valeur="reprendre")[0].startswith("✓")
    assert _dire(conn, "gerer_routine", id=ref, valeur="supprimer")[0].startswith("✓")
    assert _dire(conn, "gerer_routine", id=ref, valeur="supprimer")[0].startswith("✗")
    assert _dire(conn, "enregistrer_routine", titre="Sans heure", etapes=etapes)[0].startswith("✗")


def test_methode_suivie_seulement_apres_accord(conn):
    brut = {"titre": "Durée", "quand": "Révision", "faire": "Compte 45 min."}
    m = apprentissage.proposer(conn, brut, MERCREDI.date())
    assert m["statut"] == "proposee"
    assert apprentissage.methodes_actives(conn) == ""
    assert apprentissage.proposer(conn, brut, MERCREDI.date()) is None
    ref = f"#{m['id']}"
    assert ref in "\n".join(apprentissage.methodes_a_valider(conn))
    assert _dire(conn, "gerer_methode", id=ref, valeur="accepter") == ["✓ Méthode retenue : Durée."]
    assert "Compte 45 min." in apprentissage.methodes_actives(conn)
    assert "<methodes>" in question.message(conn, "bonjour", MERCREDI.date(), [])
    _dire(conn, "gerer_methode", id=ref, valeur="refuser")
    assert apprentissage.methodes_actives(conn) == ""
    assert (
        apprentissage.proposer(conn, brut, MERCREDI.date()) is None
    )  # refusée : jamais reproposée


@pytest.mark.parametrize("brut", [None, "x", {}, {"titre": "A", "quand": "", "faire": "B"}])
def test_methode_incomplete_ignoree(conn, brut):
    assert apprentissage.proposer(conn, brut, MERCREDI.date()) is None


def test_demande_d_evolution(conn):
    champs = {"titre": "Export PDF", "champ": "evolution", "valeur": "Exporter le bilan."}
    assert _dire(conn, "demande_evolution", **champs)[0].startswith("✓ Demande notée")
    assert _dire(conn, "demande_evolution", **champs) == []
    d = apprentissage.demandes(conn)[0]
    assert "Ajoute ceci à Jarvis : Export PDF" in d["texte"] and "Exporter le bilan." in d["texte"]
    apprentissage.cloturer(conn, d["id"], True)
    assert _dire(conn, "demande_evolution", **champs)[0].startswith("✓")  # revient : rouverte
    assert [x["faite"] for x in apprentissage.demandes(conn)] == [False]
    _dire(conn, "demande_evolution", titre="Bug", champ="correctif", valeur="Rien ne s'affiche.")
    assert "un test qui échoue" in apprentissage.demandes(conn)[0]["texte"]


# ─── Relecture du soir ───────────────────────────────────────────────────────


def test_relecture_des_discussions(db, monkeypatch, tmp_path):
    monkeypatch.setattr(discussion, "fichier_du_jour", lambda j: tmp_path / f"{j}.md")
    appels = []
    propositions = [{"titre": f"M{i}", "quand": "Q", "faire": "F"} for i in range(3)]

    def claude(message, *a, **k):
        appels.append(message)
        return {"methodes": propositions}

    monkeypatch.setattr(ia, "appeler", claude)
    jour = MERCREDI.date()
    (tmp_path / "2026-12-08.md").write_text("hier")
    assert automate.relire(jour) == 0 and not appels  # rien dit aujourd'hui
    (tmp_path / "2026-12-09.md").write_text("aujourd'hui")
    assert automate.relire(jour) == 2  # deux au plus
    assert appels[0].index("hier") < appels[0].index("aujourd'hui")
    assert len(_notifications()) == 2
    assert automate.relire(jour) == 0  # déjà connues
    assert "- M0 : F" in appels[1]


# ─── API ─────────────────────────────────────────────────────────────────────


def test_api(client):
    base = "/api/v1/automatisations"
    assert client.get(base, headers=H).json() == {"routines": [], "demandes": []}
    saisie = {"nom": "Sport", "heure": "18:00", "jours": "tous", "etapes": [RAPPEL]}
    r = client.post(f"{base}/routines", json=saisie, headers=H).json()["routines"][0]
    assert r["quand"] == "chaque jour à 18:00" and r["active"]
    assert client.post(f"{base}/routines", json=saisie, headers=H).status_code == 422
    url = f"{base}/routines/{r['id']}"
    e = client.post(f"{url}/lancer", headers=H).json()
    assert e["routines"][0]["dernier_compte"] == "✓ Rappel envoyé : Bouger"
    e = client.patch(url, json={"active": False}, headers=H).json()
    assert not e["routines"][0]["active"]
    assert client.delete(url, headers=H).json()["routines"] == []
    assert client.delete(url, headers=H).status_code == 404
    assert client.post(f"{url}/lancer", headers=H).status_code == 404

    with db_session() as conn:
        brut = {"titre": "T", "quand": "Q", "faire": "F"}
        m = apprentissage.proposer(conn, brut, MERCREDI.date())
        d = apprentissage.demander(conn, "D", "correctif", "B", MERCREDI.date())
    url = f"/api/v1/memoire/methodes/{m['id']}"
    corps = {"quand": "Q2", "faire": "F2", "statut": "active"}
    lue = client.patch(url, json=corps, headers=H).json()["methodes"][0]
    assert (lue["quand"], lue["faire"], lue["statut"]) == ("Q2", "F2", "active")
    assert client.patch(url, json={"quand": "", "faire": "x"}, headers=H).status_code == 422
    assert client.delete(url, headers=H).json()["methodes"] == []
    url = f"{base}/demandes/{d['id']}"
    assert client.patch(url, json={"faite": True}, headers=H).json()["demandes"][0]["faite"]
    assert client.delete(url, headers=H).json()["demandes"] == []


def test_faits_proposes_dits_corriges_et_oublies(conn, client):
    jour = MERCREDI.date()
    f = apprentissage.proposer_fait(conn, "Il préfère les réponses courtes.", jour)
    assert apprentissage.proposer_fait(conn, "il prefere les reponses courtes.", jour) is None
    assert apprentissage.faits_pour_claude(conn) == ""  # rien sans accord
    assert f"#{f['id']}" in "\n".join(apprentissage.faits_a_valider(conn))
    action = {"type": "gerer_fait", "id": f["id"], "valeur": "accepter"}
    executer = lambda a: discussion.executer(conn, [a], jour, MERCREDI, lambda d: [])  # noqa: E731
    assert executer(action) == ["✓ Fait retenu : Il préfère les réponses courtes."]
    assert "<faits>" in question.message(conn, "bonjour", jour, [])
    executer({**action, "valeur": "refuser"})
    assert (
        "Je retiens"
        in executer({"type": "noter_fait", "titre": "Il préfère les réponses courtes."})[0]
    )
    conn.commit()

    base = "/api/v1/memoire"
    url = f"{base}/faits/{f['id']}"
    etat = client.patch(
        url, json={"texte": "Il préfère les réponses détaillées."}, headers=H
    ).json()
    assert etat["faits"] == [
        {"id": f["id"], "texte": "Il préfère les réponses détaillées.", "statut": "active"}
    ]
    assert client.post(f"{base}/faits", json={"texte": " "}, headers=H).status_code == 422
    assert client.delete(url, headers=H).json()["faits"] == []
    assert client.delete(url, headers=H).status_code == 404
    etat = client.put(f"{base}/reglages/debut_plan", json={"valeur": "12:00"}, headers=H).json()
    assert etat["reglages"][0]["valeur"] == "12:00"
    r = client.put(f"{base}/reglages/debut_plan", json={"valeur": "23:00"}, headers=H)
    assert r.status_code == 422


def test_api_discussion_propose_une_methode(client, monkeypatch):
    sortie = {
        "reponse": "Compris.",
        "sources": [],
        "actions": [],
        "a_noter": "",
        "a_retenir": {"titre": "T", "quand": "Q.", "faire": "F."},
    }
    monkeypatch.setattr(ia, "programme", lambda: "claude")
    monkeypatch.setattr(question, "repondre", lambda *a, **k: dict(sortie))
    r = client.post("/api/v1/compagnon/discuter", json={"message": "non, plutôt F"}, headers=H)
    assert "je retiens « T » ?" in r.json()["reponse"]
    with db_session() as conn:
        assert depot.liste(conn, "methodes")[0]["statut"] == "proposee"
