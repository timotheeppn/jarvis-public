"""Agenda (Radicale) : échange des tâches avec la liste de rappels, sur un faux serveur en mémoire."""

from __future__ import annotations

import datetime as dt
import itertools

import pytest

from src.repositories import objectifs as repo
from src.services import agenda

MAINTENANT = dt.datetime(2026, 12, 8, 9, 0, tzinfo=dt.UTC)


class FauxDepot:
    """Liste de rappels en mémoire : chaque écriture change la version (etag)."""

    def __init__(self):
        self.items: dict[str, tuple[str, str]] = {}  # href -> (ics, etag)
        self._n = itertools.count(1)

    def lister(self):
        return {h: e for h, (_, e) in self.items.items()}

    def lire(self, href):
        return self.items[href][0]

    def ecrire(self, href, ics, etag=None):
        if etag and self.items.get(href, (None, None))[1] != etag:
            raise agenda.ConflitEcriture(href)
        nouveau = f'"{next(self._n)}"'
        self.items[href] = (ics, nouveau)
        return nouveau

    def supprimer(self, href):
        self.items.pop(href, None)

    # Ce que ferait l'iPhone
    def modifier_sur_iphone(self, href, **changes):
        etat = agenda.lire_vtodo(self.lire(href))
        etat.update(changes)
        self.items[href] = (
            agenda.vers_ics(etat["uid"], etat, MAINTENANT, self.lire(href)),
            f'"i{next(self._n)}"',
        )


def _sync(conn, depot):
    bilan = agenda.synchroniser(conn, depot, MAINTENANT)
    conn.commit()
    return bilan


def _tache(conn, tid):
    return repo.tache(conn, tid)


def test_une_tache_part_vers_les_rappels_puis_revient_cochee(conn):
    depot = FauxDepot()
    tid = repo.inserer_tache(conn, None, "Appeler le garage, demain", 3, "2026-12-09")
    assert _sync(conn, depot)["creees_sur_iphone"] == 1
    href = f"jarvis-tache-{tid}.ics"
    rappel = agenda.lire_vtodo(depot.lire(href))
    assert rappel == {
        "uid": f"jarvis-tache-{tid}@jarvis",
        "titre": "Appeler le garage, demain",
        "fait": False,
        "echeance": "2026-12-09",
    }
    assert "SUMMARY:Appeler le garage\\, demain" in depot.lire(href)

    depot.modifier_sur_iphone(href, fait=True, echeance="2026-12-10")
    assert _sync(conn, depot)["recues"] == 1
    t = _tache(conn, tid)
    assert t["statut"] == "fait" and t["date_echeance"] == "2026-12-10"
    assert not _sync(conn, depot)  # plus rien à échanger


def test_changement_dans_jarvis_garde_les_ajouts_de_l_iphone(conn):
    depot = FauxDepot()
    tid = repo.inserer_tache(conn, None, "Réviser", 3, None)
    _sync(conn, depot)
    href = f"jarvis-tache-{tid}.ics"
    ics, etag = depot.items[href]
    # Une note et une alarme ajoutées sur l'iPhone…
    ics = ics.replace(
        "END:VTODO",
        "DESCRIPTION:chapitre 3\r\nBEGIN:VALARM\r\nACTION:DISPLAY\r\nEND:VALARM\r\nEND:VTODO",
    )
    depot.items[href] = (ics, '"iphone"')
    _sync(conn, depot)  # reçu (rien ne change côté Jarvis)
    # … puis la tâche est reportée dans Jarvis : elles restent.
    repo.maj_echeance_tache(conn, tid, "2026-12-12")
    assert _sync(conn, depot)["envoyees"] == 1
    ics = depot.lire(href)
    assert (
        "DESCRIPTION:chapitre 3" in ics
        and "BEGIN:VALARM" in ics
        and "DUE;VALUE=DATE:20261212" in ics
    )
    assert ics.count("BEGIN:VTODO") == 1


def test_suppressions_dans_les_deux_sens(conn):
    depot = FauxDepot()
    a = repo.inserer_tache(conn, None, "A", 3, None)
    b = repo.inserer_tache(conn, None, "B", 3, None)
    _sync(conn, depot)
    depot.supprimer(f"jarvis-tache-{a}.ics")  # supprimé sur l'iPhone
    repo.annuler_tache(conn, b)  # supprimé dans Jarvis
    bilan = _sync(conn, depot)
    assert bilan["supprimees_dans_jarvis"] == 1 and bilan["supprimees_sur_iphone"] == 1
    assert _tache(conn, a)["statut"] == "annule"
    assert depot.items == {}


def test_liste_videe_sur_le_serveur_n_annule_rien(conn):
    # Radicale réinstallé ou restauré : la liste revient vide. Jarvis ne doit rien annuler.
    depot = FauxDepot()
    ids = [repo.inserer_tache(conn, None, t, 3, None) for t in ("A", "B", "C")]
    _sync(conn, depot)
    depot.items.clear()
    bilan = _sync(conn, depot)
    assert bilan["liste_vide_ignoree"] == 1 and not bilan["supprimees_dans_jarvis"]
    assert all(_tache(conn, i)["statut"] != "annule" for i in ids)


def test_un_rappel_cree_sur_l_iphone_devient_une_tache(conn):
    depot = FauxDepot()
    ics = "BEGIN:VCALENDAR\r\nBEGIN:VTODO\r\nUID:ABC-123\r\nSUMMARY:Acheter du pain\r\nDUE;TZID=Europe/Paris:20261209T180000\r\nEND:VTODO\r\nEND:VCALENDAR\r\n"
    depot.items["ABC-123.ics"] = (ics, '"x"')
    assert _sync(conn, depot)["creees_dans_jarvis"] == 1
    t = conn.execute("SELECT * FROM taches WHERE titre = 'Acheter du pain'").fetchone()
    assert t["date_echeance"] == "2026-12-09" and t["objectif_id"] is None
    # Renommée dans Jarvis : l'heure posée sur l'iPhone est gardée (même jour).
    conn.execute("UPDATE taches SET titre = 'Acheter du pain complet' WHERE id = ?", (t["id"],))
    _sync(conn, depot)
    assert "DUE;TZID=Europe/Paris:20261209T180000" in depot.lire("ABC-123.ics")
    assert "UID:ABC-123" in depot.lire("ABC-123.ics")


def test_seules_les_taches_hors_objectif_et_recentes_partent(conn):
    depot = FauxDepot()
    oid = conn.execute(
        "INSERT INTO objectifs (titre, pilier, statut) VALUES ('Projet', 'SYSTEME', 'actif') RETURNING id"
    ).fetchone()[0]
    repo.inserer_tache(conn, oid, "Dans un objectif", 3, None)
    vieille = repo.inserer_tache(conn, None, "Faite il y a longtemps", 3, None)
    conn.execute(
        "UPDATE taches SET statut = 'fait', completed_at = '2020-01-01' WHERE id = ?", (vieille,)
    )
    repo.inserer_tache(conn, None, "À faire", 3, None)
    _sync(conn, depot)
    assert [agenda.lire_vtodo(ics)["titre"] for ics, _ in depot.items.values()] == ["À faire"]


@pytest.mark.parametrize("titre", ["Un titre très long " * 8, "Émile & café ☕ " * 6])
def test_lignes_pliees_a_75_octets(titre):
    ics = agenda.vers_ics(
        "u", {"titre": titre.strip(), "fait": False, "echeance": None}, MAINTENANT
    )
    assert all(len(ligne.encode()) <= 75 for ligne in ics.split("\r\n"))
    assert agenda.lire_vtodo(ics)["titre"] == titre.strip()


def test_desactive_sans_le_lanceur(monkeypatch):
    monkeypatch.delenv("JARVIS_AGENDA", raising=False)
    assert agenda.depot_configure() is None
    assert agenda.demarrer() is False


# ─── Rendez-vous ─────────────────────────────────────────────────────────────

PARIS = __import__("zoneinfo").ZoneInfo("Europe/Paris")

CALENDRIER = (
    "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"
    "BEGIN:VEVENT\r\nUID:a\r\nSUMMARY:Dentiste\r\nLOCATION:Compiègne\\, centre\r\n"
    "DTSTART:20261208T130000Z\r\nDTEND:20261208T140000Z\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:b\r\nSUMMARY:Partiels\r\nDTSTART;VALUE=DATE:20261214\r\n"
    "DTEND;VALUE=DATE:20261217\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:c\r\nSUMMARY:Réunion\r\nDTSTART;TZID=America/New_York:20261208T090000\r\n"
    "END:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:d\r\nSUMMARY:Annulé\r\nSTATUS:CANCELLED\r\nDTSTART:20261208T100000Z\r\nEND:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


def test_lire_vevents_heures_locales_journees_et_annulations():
    e = {x["uid"]: x for x in agenda.lire_vevents(CALENDRIER, PARIS)}
    assert e["a"] == {
        "uid": "a",
        "titre": "Dentiste",
        "lieu": "Compiègne, centre",
        "journee": False,
        "debut": "2026-12-08T14:00",
        "fin": "2026-12-08T15:00",
    }
    assert (e["b"]["journee"], e["b"]["debut"], e["b"]["fin"]) == (True, "2026-12-14", "2026-12-17")
    assert e["c"]["debut"] == "2026-12-08T15:00"  # 9 h à New York = 15 h à Paris
    assert "d" not in e


class FauxAgenda:
    def evenements(self, debut, fin):
        assert debut.tzinfo is not None and fin > debut
        return [CALENDRIER]


def test_evenements_entre_filtre_et_trie(monkeypatch):
    monkeypatch.setattr(agenda, "tz", lambda: PARIS)
    jour = agenda.evenements_entre(FauxAgenda(), dt.date(2026, 12, 8), dt.date(2026, 12, 8))
    assert [e["titre"] for e in jour] == ["Dentiste", "Réunion"]
    # Une journée entière sur plusieurs jours touche chacun d'eux, et passe avant les heures.
    assert [
        e["titre"]
        for e in agenda.evenements_entre(FauxAgenda(), dt.date(2026, 12, 16), dt.date(2026, 12, 16))
    ] == ["Partiels"]
    assert agenda.evenements_entre(FauxAgenda(), dt.date(2026, 12, 17), dt.date(2026, 12, 17)) == []


def test_api_evenements(client_api, monkeypatch):
    H = {"Authorization": "Bearer secret"}
    assert client_api.get("/api/v1/agenda/evenements", headers=H).json() == {
        "actif": False,
        "erreur": None,
        "evenements": [],
    }
    monkeypatch.setattr(agenda, "depot_agenda", lambda: FauxAgenda())
    monkeypatch.setattr(agenda, "tz", lambda: PARIS)
    r = client_api.get(
        "/api/v1/agenda/evenements", headers=H, params={"debut": "2026-12-08", "fin": "2026-12-14"}
    ).json()
    assert r["actif"] and [e["titre"] for e in r["evenements"]] == [
        "Dentiste",
        "Réunion",
        "Partiels",
    ]
    assert (
        client_api.get(
            "/api/v1/agenda/evenements",
            headers=H,
            params={"debut": "2026-12-08", "fin": "2027-03-01"},
        ).status_code
        == 422
    )


@pytest.fixture
def client_api(db, monkeypatch):
    from fastapi.testclient import TestClient

    from src.api.main import app

    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.delenv("JARVIS_AGENDA", raising=False)
    return TestClient(app)


# ─── Liste « École » : devoirs, examens, révisions ──────────────────────────


def test_devoirs_examens_et_revisions_vont_dans_la_liste_ecole(conn):
    from src.services import revisions

    cours = conn.execute(
        "INSERT INTO cours_ecole (semestre, code, intitule) VALUES ('A26', 'AI03', 'Tests') RETURNING id"
    ).fetchone()[0]
    examen = conn.execute(
        "INSERT INTO taches (titre, priorite, date_echeance, cours_id, genre) "
        "VALUES ('Final 14h', 2, '2027-01-06', ?, 'examen') RETURNING id",
        (cours,),
    ).fetchone()[0]
    plan = {
        "jours": [
            {
                "date": "2026-12-08",
                "taches": [{"id": "a", "uv": "AI03", "titre": "Fiche", "heures": 1.5}],
            }
        ]
    }
    revisions.creer_taches_du_jour(conn, dt.date(2026, 12, 8), {"a26": plan})
    repo.inserer_tache(conn, None, "Courses", 3, None)

    ecole, jarvis = FauxDepot(), FauxDepot()
    agenda.synchroniser(conn, ecole, MAINTENANT, agenda.LISTE_ECOLE)
    agenda.synchroniser(conn, jarvis, MAINTENANT)
    conn.commit()
    titres = lambda d: sorted(agenda.lire_vtodo(ics)["titre"] for ics, _ in d.items.values())  # noqa: E731
    assert titres(ecole) == ["AI03 · Fiche (1 h 30)", "Examen AI03 · Final 14h"]
    assert titres(jarvis) == ["Courses"]

    # Renommé et coché sur l'iPhone : Jarvis garde son titre sans le préfixe.
    ecole.modifier_sur_iphone(
        f"jarvis-tache-{examen}.ics", titre="Examen AI03 · Final 14h salle B", fait=True
    )
    assert agenda.synchroniser(conn, ecole, MAINTENANT, agenda.LISTE_ECOLE)["recues"] == 1
    t = _tache(conn, examen)
    assert (t["titre"], t["statut"], t["genre"]) == ("Final 14h salle B", "fait", "examen")
    assert not agenda.synchroniser(conn, ecole, MAINTENANT, agenda.LISTE_ECOLE)


def test_revisions_crees_une_seule_fois_par_jour(conn):
    from src.services import revisions

    plan = {
        "jours": [
            {
                "date": "2026-12-08",
                "taches": [
                    {"id": "x", "uv": "RV01", "titre": "Cours", "heures": 2},
                    {"id": "en", "uv": "LH16", "titre": "15 min d'anglais", "heures": 0.25},
                ],
            },
            {
                "date": "2026-12-09",
                "taches": [{"id": "y", "uv": "AI09", "titre": "Exercices", "heures": 1}],
            },
        ]
    }
    assert revisions.creer_taches_du_jour(conn, dt.date(2026, 12, 8), {"p": plan}) == 2
    assert revisions.creer_taches_du_jour(conn, dt.date(2026, 12, 8), {"p": plan}) == 0
    titres = [
        r[0]
        for r in conn.execute(
            "SELECT titre FROM taches WHERE date_echeance = '2026-12-08' ORDER BY id"
        )
    ]
    assert titres == ["RV01 · Cours (2 h)", "LH16 · 15 min d'anglais"]
    conn.execute(
        "UPDATE taches SET statut = 'fait' WHERE id = "
        "(SELECT tache_id FROM revisions_taches WHERE element = 'x')"
    )
    plan["nom"], plan["source"] = "Révisions A26", "https://exemple.test/plan"
    (r,) = revisions.resume(conn, dt.date(2026, 12, 8), {"p": plan})
    assert (r["nom"], r["source"], r["fin"], r["a_jour"]) == (
        "Révisions A26",
        "https://exemple.test/plan",
        "2026-12-09",
        True,
    )
    assert r["uvs"] == [
        {"uv": "RV01", "faites_min": 120, "prevues_min": 120},
        {"uv": "AI09", "faites_min": 0, "prevues_min": 60},
    ]
    assert r["prochains"] == [{"date": "2026-12-09", "seances": ["AI09 · Exercices (1 h)"]}]
    assert r["aujourdhui"] == [
        {"titre": "RV01 · Cours (2 h)", "fait": True},
        {"titre": "LH16 · 15 min d'anglais", "fait": False},
    ]
    plan["source"] = "javascript:alert(1)"
    assert revisions.resume(conn, dt.date(2026, 12, 8), {"p": plan})[0]["source"] is None


def test_journee_desactivee_sans_le_lanceur(monkeypatch):
    from src.services import journee

    monkeypatch.delenv("JARVIS_QUOTIDIEN", raising=False)
    assert journee.demarrer() is False


def test_taches_des_objectifs_dans_la_liste_objectifs(conn):
    actif = conn.execute(
        "INSERT INTO objectifs (titre, pilier, statut) VALUES ('Permis B', 'SYSTEME', 'actif') RETURNING id"
    ).fetchone()[0]
    archive = conn.execute(
        "INSERT INTO objectifs (titre, pilier, statut) VALUES ('Vieux', 'SYSTEME', 'abandonne') RETURNING id"
    ).fetchone()[0]
    tid = repo.inserer_tache(conn, actif, "Réserver l'examen", 3, "2026-12-15")
    repo.inserer_tache(conn, archive, "Oubliée", 3, None)
    objectifs, jarvis = FauxDepot(), FauxDepot()
    agenda.synchroniser(conn, objectifs, MAINTENANT, agenda.LISTE_OBJECTIFS)
    agenda.synchroniser(conn, jarvis, MAINTENANT)
    assert jarvis.items == {}
    ics = objectifs.lire(f"jarvis-tache-{tid}.ics")
    assert "SUMMARY:Réserver l'examen" in ics and "DESCRIPTION:Objectif : Permis B" in ics
    assert len(objectifs.items) == 1

    # Cochée sur l'iPhone : faite dans Jarvis, l'objectif avance.
    objectifs.modifier_sur_iphone(f"jarvis-tache-{tid}.ics", fait=True)
    agenda.synchroniser(conn, objectifs, MAINTENANT, agenda.LISTE_OBJECTIFS)
    assert _tache(conn, tid)["statut"] == "fait"
    assert "DESCRIPTION:Objectif : Permis B" in objectifs.lire(f"jarvis-tache-{tid}.ics")


# ─── Rendez-vous de la note → Calendrier ─────────────────────────────────────


def test_rendez_vous_envoyes_modifies_et_retires(conn):
    rid = conn.execute(
        "INSERT INTO rendez_vous (titre, date, heure_debut) VALUES ('Dentiste', '2026-12-10', '14:00') RETURNING id"
    ).fetchone()[0]
    conn.execute("INSERT INTO rendez_vous (titre, date) VALUES ('Salon', '2026-12-12')")
    cal = FauxDepot()
    assert agenda.synchroniser_rendez_vous(conn, cal, MAINTENANT)["rdv_envoyes"] == 2
    ics = cal.lire(f"jarvis-rdv-{rid}.ics")
    assert "DTSTART:20261210T130000Z" in ics and "DTEND:20261210T140000Z" in ics  # Paris : UTC+1
    assert "DTSTART;VALUE=DATE:20261212" in cal.lire(f"jarvis-rdv-{rid + 1}.ics")
    assert not agenda.synchroniser_rendez_vous(conn, cal, MAINTENANT)

    conn.execute("UPDATE rendez_vous SET heure_debut = '15:00' WHERE id = ?", (rid,))
    assert agenda.synchroniser_rendez_vous(conn, cal, MAINTENANT)["rdv_modifies"] == 1
    assert "DTSTART:20261210T140000Z" in cal.lire(f"jarvis-rdv-{rid}.ics")
    conn.execute("DELETE FROM rendez_vous WHERE id = ?", (rid,))
    assert agenda.synchroniser_rendez_vous(conn, cal, MAINTENANT)["rdv_retires"] == 1
    assert list(cal.items) == [f"jarvis-rdv-{rid + 1}.ics"]


# ─── Rappel du soir (21 h 45) ────────────────────────────────────────────────


@pytest.fixture
def soir(monkeypatch):
    from src.services import soiree

    soiree._ecrits.clear()
    monkeypatch.setattr(soiree.journal_svc, "lire", lambda jour: {"humeur": 4})
    monkeypatch.setattr(soiree, "get_secret", lambda *a, **k: "https://jarvis.exemple/")
    return soiree


def test_rappel_du_soir(conn, soir):
    conn.execute(
        "INSERT INTO taches (titre, priorite, date_echeance, genre) VALUES ('TD05', 2, '2026-12-09', 'devoir')"
    )
    plan = {
        "jours": [
            {
                "date": "2026-12-09",
                "taches": [{"id": "a", "uv": "AI03", "titre": "Fiche", "heures": 1.5}],
            }
        ]
    }
    liste = FauxDepot()
    liste.items["jarvis-soir-2026-12-07.ics"] = (
        "BEGIN:VTODO\nEND:VTODO",
        '"0"',
    )  # celui d'avant-hier
    assert soir.rappel_du_soir(conn, liste, None, MAINTENANT, {"a26": plan})
    assert list(liste.items) == ["jarvis-soir-2026-12-08.ics"]
    ics = agenda._deplier(liste.lire("jarvis-soir-2026-12-08.ics"))
    texte = "\n".join(ics)
    assert "DUE:20261208T204500Z" in texte and "TRIGGER;VALUE=DATE-TIME:20261208T204500Z" in texte
    resume = agenda.lire_vtodo(liste.lire("jarvis-soir-2026-12-08.ics"))["titre"]
    assert (
        resume.startswith("Remplis ta journée dans Jarvis (")
        and "demain : Devoir · TD05 +1" in resume
    )
    assert "AI03 · Fiche (1 h 30)" in texte and "URL:https://jarvis.exemple/" in texte

    # Même contenu : pas de réécriture. Ignoré par la synchro des tâches.
    assert not soir.rappel_du_soir(conn, liste, None, MAINTENANT, {"a26": plan})
    assert not agenda.synchroniser(conn, liste, MAINTENANT)["creees_dans_jarvis"]

    # Coché sur l'iPhone : plus touché, même si le contenu change.
    liste.modifier_sur_iphone("jarvis-soir-2026-12-08.ics", fait=True)
    assert not soir.rappel_du_soir(conn, liste, None, MAINTENANT, {})


def test_rappel_du_soir_pas_apres_l_heure(conn, soir):
    liste = FauxDepot()
    tard = dt.datetime(2026, 12, 8, 21, 0, tzinfo=dt.UTC)  # 22 h à Paris
    assert not soir.rappel_du_soir(conn, liste, None, tard, {})
    assert liste.items == {}


def test_contenu_du_rappel():
    from src.services import soiree

    titre, notes = soiree.contenu([], dt.date(2026, 12, 9), [], "")
    assert titre == "Journée remplie dans Jarvis"
    assert notes == "Rien de prévu demain (mercredi 9 décembre)."
