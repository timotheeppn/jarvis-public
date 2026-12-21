"""Boîte Gmail → Jarvis : lecture, tri, rendez-vous, notifications, relève IMAP simulée.

Aucun réseau ni Claude : IMAP est remplacé par un faux serveur, Claude par une fonction.
"""

from __future__ import annotations

import datetime as dt
from email.message import EmailMessage

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.cerveau import ia
from src.cerveau import mails as cerveau_mails
from src.database.connection import db_session
from src.services import mails

REF = dt.date(2026, 12, 15)
H = {"Authorization": "Bearer secret"}


def brut(
    de="Cabinet <rdv@cabinet.fr>",
    sujet="Votre rendez-vous",
    texte="Bonjour, votre rendez-vous est confirmé jeudi à 14h.",
    html=None,
    ics=None,
    liste=False,
    mid="<1@test>",
) -> bytes:
    m = EmailMessage()
    m["From"], m["Subject"], m["Message-ID"] = de, sujet, mid
    if liste:
        m["List-Unsubscribe"] = "<mailto:stop@pub.fr>"
    m.set_content(texte)
    if html:
        m.add_alternative(html, subtype="html")
    if ics:
        m.add_attachment(ics.encode(), maintype="text", subtype="calendar", filename="invite.ics")
    return m.as_bytes()


ICS = """BEGIN:VCALENDAR
METHOD:REQUEST
BEGIN:VEVENT
UID:abc
SUMMARY:Entretien de stage
LOCATION:Lyon
DTSTART;TZID=Europe/Paris:20261218T100000
DTEND;TZID=Europe/Paris:20261218T110000
END:VEVENT
END:VCALENDAR
"""


# ── Lecture et tri (pur) ──────────────────────────────────────────────────────


def test_lire_mail_texte_et_invitation():
    m = mails.lire_mail(brut(ics=ICS))
    assert m["adresse"] == "rdv@cabinet.fr" and m["sujet"] == "Votre rendez-vous"
    assert "jeudi à 14h" in m["texte"] and len(m["invitations"]) == 1
    assert m["en_nombre"] is False


def test_lire_mail_html_seul_nettoye():
    m = EmailMessage()
    m["From"], m["Subject"] = "a@b.fr", "x"
    m.set_content("<p>Rendez-vous&nbsp;<b>lundi</b></p><script>x()</script>", subtype="html")
    assert mails.lire_mail(m.as_bytes())["texte"] == "Rendez-vous lundi"


@pytest.mark.parametrize(
    ("kwargs", "genre"),
    [
        ({"de": "GitHub <notifications@github.com>"}, "github"),
        ({"de": "noreply@github.com", "sujet": "[GitHub] Sudo email verification code"}, None),
        ({"de": "Healthchecks.io <alerts@healthchecks.io>"}, "healthchecks"),
        ({"ics": ICS}, "invitation"),
        ({}, "a_lire"),
        ({"liste": True}, None),  # newsletter, même si elle parle de rendez-vous
        ({"liste": True, "sujet": "[ab01] Final exam - information"}, "a_lire"),  # liste d'une UV
        ({"sujet": "Votre facture", "texte": "Montant : 12 €"}, None),
        ({"sujet": "Cours d'AI05 déplacé", "texte": "Le cours aura lieu vendredi."}, "a_lire"),
        (
            {"sujet": "Votre dossier", "texte": "Merci de nous transmettre un justificatif."},
            "a_lire",
        ),
        # une relance de paiement est lue même envoyée en nombre, pas une promotion
        (
            {"liste": True, "sujet": "Paiement refusé", "texte": "Votre paiement a échoué."},
            "a_lire",
        ),
        ({"liste": True, "sujet": "Promo -50 %", "texte": "Paiement en 3 fois"}, None),
    ],
)
def test_classer(kwargs, genre):
    assert mails.classer(mails.lire_mail(brut(**kwargs))) == genre


def test_une_adresse_qui_imite_healthchecks_n_est_pas_une_alerte():
    mail = mails.lire_mail(brut(de="alerts@fauxhealthchecks.io", sujet="DOWN | jarvis"))
    assert mails.classer(mail) != "healthchecks"


def test_etat_healthchecks():
    assert mails.etat_healthchecks("DOWN | jarvis") == "panne"
    assert mails.etat_healthchecks('The check "jarvis" is UP.') == "retour"
    assert mails.etat_healthchecks("Rapport mensuel") is None


def test_invitation_annulee_ou_passee_ignoree():
    annulee = ICS.replace("METHOD:REQUEST", "METHOD:CANCEL")
    assert mails.rdv_des_invitations(mails.lire_mail(brut(ics=annulee)), REF) == []
    passee = ICS.replace("20261218", "20261201")
    assert mails.rdv_des_invitations(mails.lire_mail(brut(ics=passee)), REF) == []
    (rdv,) = mails.rdv_des_invitations(mails.lire_mail(brut(ics=ICS)), REF)
    assert rdv == {
        "titre": "Entretien de stage",
        "date": "2026-12-18",
        "heure_debut": "10:00",
        "heure_fin": "11:00",
        "lieu": "Lyon",
    }


def _verifier(*actions):
    return cerveau_mails.verifier({"actions": list(actions)}, REF)


def test_verification_de_ce_que_claude_propose():
    ok = {"type": "rdv", "titre": " Dentiste ", "date": "2026-12-17", "heure_debut": "14h"}
    assert _verifier(ok) == [
        {
            "type": "rdv",
            "titre": "Dentiste",
            "date": "2026-12-17",
            "heure_debut": "14:00",
            "heure_fin": None,
            "lieu": None,
            "uv": None,
        }
    ]
    assert _verifier() == [] and cerveau_mails.verifier({"rdv": True}, REF) == []
    assert _verifier({**ok, "date": "2026-12-01"}) == []  # passé
    assert _verifier({**ok, "titre": ""}) == []
    assert _verifier({**ok, "heure_fin": "13:00"})[0]["heure_fin"] is None
    assert _verifier({"type": "supprimer_tout"}) == []  # type inconnu
    tache = {"type": "tache", "titre": " Fournir  l'attestation à la CAF ", "date": "2026-12-01"}
    assert _verifier(tache)[0] | {"id": ""} == {
        "type": "tache",
        "id": "",
        "titre": "Fournir l'attestation à la CAF",
        "date": "2026-12-15",
        "heure_debut": "",
        "heure_fin": "",
        "valeur": "",
    }  # fmt: skip  (échéance passée : aujourd'hui)
    cours = {"type": "modifier_cours", "id": "2026-12-21 08:00", "lieu": "FA200"}
    assert _verifier(cours)[0]["champ"] == "FA200"  # la salle, là où l'attend executer
    assert len(_verifier(*[tache] * 5)) == cerveau_mails.ACTIONS_MAX


def test_message_a_claude_borne_avec_l_etat(conn):
    conn.execute(
        "INSERT INTO rendez_vous (titre, date, heure_debut) VALUES ('Dentiste', '2026-12-17', '14:00')"
    )
    conn.execute("INSERT INTO taches (titre) VALUES ('Fournir le RIB à la CAF')")
    mail = mails.lire_mail(brut(texte="x" * 20_000))
    texte = cerveau_mails.message(conn, mail, REF)
    assert len(texte) < cerveau_mails.TAILLE_MAX + 3000
    assert "#1 2026-12-17 14:00" in texte and "Fournir le RIB à la CAF" in texte


# ── Effets en base ────────────────────────────────────────────────────────────


def _rdvs():
    with db_session() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM rendez_vous ORDER BY id")]


def _notifs():
    with db_session() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM notifications ORDER BY id")]


def test_rdv_par_claude_ajoute_une_fois_avec_notification(db, monkeypatch):
    monkeypatch.setattr(ia, "programme", lambda: "claude")
    trouve = {"type": "rdv", "titre": "Dentiste", "date": "2026-12-17", "heure_debut": "14:00",
              "heure_fin": None, "lieu": "Paris", "uv": None}  # fmt: skip
    mail = mails.lire_mail(brut())
    for _ in range(2):  # le même rendez-vous, reçu deux fois, n'est ajouté qu'une fois
        with db_session() as conn:
            mails.traiter(conn, mail, REF, extraire=lambda c, m, r: [trouve])
    (rdv,) = _rdvs()
    assert (rdv["titre"], rdv["date"], rdv["heure_debut"]) == ("Dentiste", "2026-12-17", "14:00")
    assert "Lieu : Paris" in rdv["description"] and "rdv@cabinet.fr" in rdv["description"]
    (n,) = _notifs()
    assert n["source"] == "rdv" and n["titre"] == "RDV ajouté : Dentiste"
    assert n["texte"].startswith("jeudi 17 décembre, 14:00 · Paris") and n["rdv_id"] == rdv["id"]


def test_sans_ia_seules_les_invitations_comptent(db):
    with db_session() as conn:  # JARVIS_IA=0 dans les tests
        assert mails.traiter(conn, mails.lire_mail(brut()), REF)["ia"] == 0
        mails.traiter(conn, mails.lire_mail(brut(ics=ICS)), REF)
    assert [r["titre"] for r in _rdvs()] == ["Entretien de stage"]


def test_github_et_healthchecks(db):
    gh = brut(
        de="GitHub <notifications@github.com>",
        sujet="[tim/jarvis] Run failed: CI - main",
        texte="CI a échoué.\nVoir https://github.com/tim/jarvis/actions/runs/1 pour le détail.",
    )
    down = brut(de="alerts@healthchecks.io", sujet="DOWN | jarvis")
    up = brut(de="alerts@healthchecks.io", sujet="UP | jarvis")
    with db_session() as conn:
        for b in (gh, down, down, up):
            mails.traiter(conn, mails.lire_mail(b), REF)
    n = _notifs()
    assert [x["titre"] for x in n] == [
        "[tim/jarvis] Run failed: CI - main",
        "Serveur Jarvis en panne",  # une seule fois par état
        "Serveur Jarvis de retour",
    ]
    assert n[0]["lien"] == "https://github.com/tim/jarvis/actions/runs/1"
    assert n[0]["texte"] == "CI a échoué."


# ── API ───────────────────────────────────────────────────────────────────────


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    return TestClient(app)


def test_api_lire_et_annuler(client):
    with db_session() as conn:
        mails.traiter(conn, mails.lire_mail(brut(ics=ICS)), REF)
        mails.traiter(conn, mails.lire_mail(brut(de="a@healthchecks.io", sujet="DOWN")), REF)
    r = client.get("/api/v1/notifications", headers=H).json()
    assert r["non_lues"] == 2 and len(r["notifications"]) == 2
    rdv_notif, panne = sorted(r["notifications"], key=lambda n: n["id"])

    assert client.post(f"/api/v1/notifications/{panne['id']}/annuler", headers=H).status_code == 404
    annulee = client.post(f"/api/v1/notifications/{rdv_notif['id']}/annuler", headers=H).json()
    assert (
        annulee["rdv_id"] is None and annulee["lue"] == 1 and annulee["texte"].startswith("Annulé")
    )
    assert _rdvs() == []

    assert client.post(f"/api/v1/notifications/{panne['id']}/lue", headers=H).json() == {"lues": 1}
    assert client.get("/api/v1/notifications?non_lues=true", headers=H).json()["non_lues"] == 0
    assert client.post("/api/v1/notifications/999/lue", headers=H).status_code == 404
    assert client.post("/api/v1/notifications/lues", headers=H).json() == {"lues": 0}


def test_api_relever_sans_reglage(client):
    r = client.post("/api/v1/mails/relever", headers=H)
    assert r.status_code == 409 and "MAILS_UTILISATEUR" in r.json()["detail"]


# ── Relève IMAP simulée ───────────────────────────────────────────────────────


class FauxImap:
    """Boîte de deux mails ; vérifie que la boîte est ouverte en lecture seule."""

    boite = {
        b"1": brut(ics=ICS, mid="<a@x>"),
        b"2": brut(de="a@healthchecks.io", sujet="DOWN", mid="<b@x>"),
    }

    def __init__(self, hote, timeout):
        assert hote == "imap.gmail.com"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, utilisateur, mot_de_passe):
        assert (utilisateur, mot_de_passe) == ("moi@gmail.com", "app")

    def select(self, dossier, readonly):
        assert readonly is True

    def uid(self, commande, *args):
        if commande == "search":
            assert args[1:] == ("SINCE", "13-Dec-2026")
            return "OK", [b" ".join(self.boite)]
        uids, quoi = args
        if "HEADER.FIELDS" in quoi:
            reponse = []
            for uid in uids.split(b","):
                mid = b"<a@x>" if uid == b"1" else b"<b@x>"
                reponse += [
                    (
                        b"%s (UID %s BODY[...] {20}" % (uid, uid),
                        b"Message-ID: " + mid + b"\r\n\r\n",
                    ),
                    b")",
                ]
            return "OK", reponse
        assert quoi.startswith("(BODY.PEEK[]")  # PEEK : le mail reste non lu dans Gmail
        return "OK", [(b"1 (UID %s BODY[]<0> {9}" % uids, self.boite[uids]), b")"]


def test_relever_une_seule_fois(db, monkeypatch):
    monkeypatch.setenv("MAILS_UTILISATEUR", "moi@gmail.com")
    monkeypatch.setenv("MAILS_MOT_DE_PASSE", "app")
    monkeypatch.setattr(mails.imaplib, "IMAP4_SSL", FauxImap)
    maintenant = dt.datetime(2026, 12, 15, 9, 0)
    premier = mails.relever(maintenant)
    assert premier["lus"] == 2 and premier["rdv"] == 1 and premier["healthchecks"] == 1
    assert mails.relever(maintenant)["lus"] == 0  # déjà traités
    assert len(_rdvs()) == 1 and len(_notifs()) == 2


def test_une_seule_releve_a_la_fois(db, monkeypatch):
    monkeypatch.setenv("MAILS_UTILISATEUR", "moi@gmail.com")
    monkeypatch.setenv("MAILS_MOT_DE_PASSE", "app")
    monkeypatch.setattr(mails.imaplib, "IMAP4_SSL", FauxImap)
    with mails._releve:  # une relève tourne déjà (tâche de fond)
        with pytest.raises(mails.ReleveEnCours):
            mails.relever(dt.datetime(2026, 12, 15, 9, 0))
    assert mails.relever(dt.datetime(2026, 12, 15, 9, 0))["lus"] == 2  # libre ensuite


class DeuxiemeBoiteRefusee(FauxImap):
    def login(self, utilisateur, mot_de_passe):
        if utilisateur == "autre@gmail.com":
            raise mails.imaplib.IMAP4.error("AUTHENTICATIONFAILED")
        super().login(utilisateur, mot_de_passe)


def test_plusieurs_boites_une_en_echec(db, monkeypatch):
    monkeypatch.setenv("MAILS_UTILISATEUR", "moi@gmail.com")
    monkeypatch.setenv("MAILS_MOT_DE_PASSE", "app")
    monkeypatch.setenv("MAILS_UTILISATEUR_3", "autre@gmail.com")  # un numéro peut manquer
    monkeypatch.setenv("MAILS_MOT_DE_PASSE_3", "x")
    assert mails.comptes() == [("moi@gmail.com", "app"), ("autre@gmail.com", "x")]
    monkeypatch.setattr(mails.imaplib, "IMAP4_SSL", DeuxiemeBoiteRefusee)
    bilan = mails.relever(dt.datetime(2026, 12, 15, 9, 0))
    assert bilan["lus"] == 2 and bilan["boites_en_echec"] == 1


def test_toutes_les_boites_en_echec(db, monkeypatch):
    monkeypatch.setenv("MAILS_UTILISATEUR", "autre@gmail.com")
    monkeypatch.setenv("MAILS_MOT_DE_PASSE", "x")
    monkeypatch.setattr(mails.imaplib, "IMAP4_SSL", DeuxiemeBoiteRefusee)
    with pytest.raises(mails.imaplib.IMAP4.error):
        mails.relever(dt.datetime(2026, 12, 15, 9, 0))


# ── Examens ───────────────────────────────────────────────────────────────────

CONVOCATION = """Bonjour,
Vous trouverez ci-dessous vos dates et heures des examens finaux :
AB01 : le 06/01/2027 de 14:00 à 15:30, salle BF A 500, place 20
CD02 : le 07/01/2027 de 11:00 à 13:00, salle Halle des sports, place 18
EF03 : le 01/12/2026 de 08:00 à 10:00, salle X, place 1
Bonnes révisions."""


def _examens():
    with db_session() as conn:
        return [
            dict(r)
            for r in conn.execute(
                "SELECT titre, date_echeance, cours_id FROM taches WHERE genre = 'examen' ORDER BY id"
            )
        ]


def _cours(code: str) -> int:
    with db_session() as conn:
        return conn.execute(
            "INSERT INTO cours_ecole (semestre, code, intitule, en_cours) VALUES ('A26', ?, 'UV', 1)",
            (code,),
        ).lastrowid


def test_convocation_examens_sur_la_page_ecole(db):
    ab01 = _cours("AB01")
    mail = mails.lire_mail(
        brut(de="sae@ecole.fr", sujet="Convocation aux examens", texte=CONVOCATION)
    )
    assert mails.classer(mail) == "examens"
    for _ in range(2):  # convocation reçue deux fois : examens ajoutés une fois
        with db_session() as conn:
            mails.traiter(conn, mail, REF)
    assert _examens() == [
        {
            "titre": "Final 14:00–15:30, BF A 500, place 20",
            "date_echeance": "2027-01-06",
            "cours_id": ab01,
        },
        {
            "titre": "CD02 final 11:00–13:00, Halle des sports, place 18",
            "date_echeance": "2027-01-07",
            "cours_id": None,
        },
    ]  # EF03 est passé : ignoré
    assert [n["titre"] for n in _notifs()] == ["Examen ajouté : AB01", "Examen ajouté : CD02"]


def test_examen_deja_saisi_a_la_main_pas_en_double(db):
    ab01 = _cours("AB01")
    with db_session() as conn:
        conn.execute(
            "INSERT INTO taches (titre, date_echeance, cours_id, genre) VALUES ('Final 14h', '2027-01-06', ?, 'examen')",
            (ab01,),
        )
        mails.traiter(conn, mails.lire_mail(brut(texte=CONVOCATION)), REF)
    assert [e["titre"] for e in _examens()] == [
        "Final 14h",
        "CD02 final 11:00–13:00, Halle des sports, place 18",
    ]


def test_examen_annonce_par_un_enseignant_via_claude(db, monkeypatch):
    monkeypatch.setattr(ia, "programme", lambda: "claude")
    ab01 = _cours("AB01")
    brut_claude = {"actions": [{"type": "rdv", "titre": "Examen final AB01", "date": "2027-01-06",
                                "heure_debut": "14h", "lieu": "FA500", "uv": "ab01"}]}  # fmt: skip
    mail = mails.lire_mail(
        brut(sujet="[ab01] Examen final", texte="L'examen aura lieu le 6 janvier à 14h")
    )
    with db_session() as conn:
        mails.traiter(
            conn, mail, REF, extraire=lambda c, m, r: cerveau_mails.verifier(brut_claude, r)
        )
    assert _examens() == [
        {"titre": "Final 14:00, FA500", "date_echeance": "2027-01-06", "cours_id": ab01}
    ]
    assert _rdvs() == []  # un examen va sur la page École, pas dans les rendez-vous


def test_vieilles_alertes_healthchecks_ignorees(db):
    def alerte(sujet, date):
        m = EmailMessage()
        m["From"], m["Subject"], m["Date"] = "alerts@healthchecks.io", sujet, date
        m.set_content("x")
        return mails.lire_mail(m.as_bytes())

    maintenant = dt.datetime(2026, 12, 15, 11, 0, tzinfo=dt.UTC)
    vieille = alerte("DOWN | jarvis", "Sun, 13 Dec 2026 08:00:00 +0000")
    recente = alerte("UP | jarvis", "Tue, 15 Dec 2026 11:40:00 +0100")  # 10:40 UTC
    assert recente["recu_le"] == dt.datetime(2026, 12, 15, 10, 40, tzinfo=dt.UTC)
    with db_session() as conn:
        assert mails.traiter(conn, vieille, REF, maintenant=maintenant)["healthchecks"] == 0
        assert mails.traiter(conn, recente, REF, maintenant=maintenant)["healthchecks"] == 1
    assert [n["titre"] for n in _notifs()] == ["Serveur Jarvis de retour"]
    assert mails.lire_mail(brut())["recu_le"] is None  # sans en-tête Date


# ── Mails qui changent l'agenda, l'emploi du temps ou les tâches ──────────────

EDT = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:ai09-cours
SUMMARY:AI09 (Cours)
DTSTART;TZID=Europe/Paris:20260907T080000
DTEND;TZID=Europe/Paris:20260907T100000
RRULE:FREQ=WEEKLY;BYDAY=MO
LOCATION:FA106
END:VEVENT
END:VCALENDAR
"""
LUNDI = dt.date(2026, 12, 21)


def _lire(
    actions, sujet="Changement de rendez-vous", de="Scolarité <scol@utc.fr>", maintenant=None
):
    """Traite un mail dont Claude (simulé) a lu ces actions, passées par la vraie vérification."""
    mail = mails.lire_mail(brut(de=de, sujet=sujet, texte="Bonjour, voir l'objet."))
    with db_session() as conn:
        return mails.traiter(
            conn, mail, REF, maintenant=maintenant,
            extraire=lambda c, m, r: cerveau_mails.verifier({"actions": actions}, r),
        )  # fmt: skip


@pytest.fixture
def avec_ia(db, monkeypatch):
    monkeypatch.setattr(ia, "programme", lambda: "claude")


def test_relance_de_paiement_et_demande_de_la_caf_deviennent_des_taches(avec_ia):
    paiement = {"type": "tache", "titre": "Régulariser le paiement Free Mobile", "date": ""}
    caf = {
        "type": "tache",
        "titre": "Fournir l'attestation de loyer à la CAF",
        "date": "2026-12-31",
    }
    assert _lire([paiement], sujet="Paiement refusé", de="Free <noreply@free.fr>")["tache"] == 1
    _lire([caf], sujet="Pièce manquante", de="CAF <ne-pas-repondre@caf.fr>")
    _lire([caf], sujet="Relance : pièce manquante", de="CAF <ne-pas-repondre@caf.fr>")  # relance
    with db_session() as conn:
        taches = [dict(r) for r in conn.execute(
            "SELECT titre, date_echeance, description FROM taches ORDER BY id")]  # fmt: skip
    assert [(t["titre"], t["date_echeance"]) for t in taches] == [
        ("Régulariser le paiement Free Mobile", None),
        ("Fournir l'attestation de loyer à la CAF", "2026-12-31"),
    ]
    assert taches[1]["description"] == (
        "Depuis le mail « Pièce manquante » de ne-pas-repondre@caf.fr"
    )
    assert [(n["source"], n["titre"]) for n in _notifs()] == [
        ("tache", "Tâche ajoutée"), ("tache", "Tâche ajoutée")
    ]  # fmt: skip
    assert _notifs()[1]["texte"] == (
        "Fournir l'attestation de loyer à la CAF, pour jeudi 31 décembre. "
        "(mail de ne-pas-repondre@caf.fr)"
    )


def test_un_mail_deplace_puis_annule_un_rendez_vous(avec_ia):
    with db_session() as conn:
        conn.execute(
            "INSERT INTO rendez_vous (titre, date, heure_debut, heure_fin) "
            "VALUES ('Dentiste', '2026-12-17', '14:00', '14:30')"
        )
    _lire([{"type": "modifier_rdv", "id": "1", "date": "2026-12-18", "heure_debut": "09:00"}])
    (rdv,) = _rdvs()
    assert (rdv["date"], rdv["heure_debut"], rdv["heure_fin"]) == ("2026-12-18", "09:00", "09:30")
    _lire([{"type": "modifier_rdv", "id": "1", "valeur": "annule"}])
    _lire([{"type": "modifier_rdv", "id": "99", "valeur": "annule"}])  # introuvable : rien
    assert _rdvs() == []
    assert [n["titre"] for n in _notifs()] == ["Rendez-vous déplacé", "Rendez-vous supprimé"]


def test_un_mail_deplace_annule_puis_retablit_un_cours(avec_ia, monkeypatch, tmp_path):
    from src.services import emploi_du_temps as edt

    monkeypatch.setenv("JARVIS_EDT", str(tmp_path))
    (tmp_path / "edt.ics").write_text(EDT)

    def cours(jour):
        with db_session() as conn:
            return [
                (c["debut"][11:], c["fin"][11:], c["lieu"])
                for c in edt.evenements_du_jour(jour, conn)
            ]

    deplace = {"type": "modifier_cours", "id": "2026-12-21 08:00", "date": "2026-12-22",
               "heure_debut": "10:00", "lieu": "FA200"}  # fmt: skip
    assert _lire([deplace], sujet="AI09 : cours déplacé")["rdv"] == 1
    assert cours(LUNDI) == []
    assert cours(LUNDI + dt.timedelta(days=1)) == [("10:00", "12:00", "FA200")]
    assert cours(LUNDI + dt.timedelta(days=7)) == [("08:00", "10:00", "FA106")]  # les autres lundis
    _lire([{"type": "modifier_cours", "id": "2026-12-22 10:00", "valeur": "annule"}])
    assert cours(LUNDI + dt.timedelta(days=1)) == []
    with db_session() as conn:
        assert "[2026-12-21 08:00] AI09 (Cours) : ANNULÉ" in cerveau_mails.etat(conn, REF)
    _lire([{"type": "modifier_cours", "id": "2026-12-21 08:00", "valeur": "retablir"}])
    assert cours(LUNDI) == [("08:00", "10:00", "FA106")]
    assert [(n["titre"], n["texte"]) for n in _notifs()] == [
        (
            "Cours déplacé",
            "AI09 (Cours), mardi 22 décembre 10:00–12:00, salle FA200. (mail de scol@utc.fr)",
        ),
        ("Cours annulé", "AI09 (Cours), mardi 22 décembre 10:00. (mail de scol@utc.fr)"),
        ("Cours rétabli", "AI09 (Cours), lundi 21 décembre 08:00. (mail de scol@utc.fr)"),
    ]


def test_un_rdv_lu_dans_un_mail_refait_le_plan_du_jour(avec_ia):
    jeudi = "2026-12-17"
    with db_session() as conn:
        tache = conn.execute(
            "INSERT INTO taches (titre, date_echeance) VALUES ('Réviser AI09 ~1h', ?)", (jeudi,)
        ).lastrowid
        conn.execute(
            "INSERT INTO plan_creneaux (date, debut, fin, titre, statut, tache_id) "
            "VALUES (?, '08:00', '09:00', 'Réviser AI09 ~1h', 'prevu', ?)",
            (jeudi, tache),
        )
    rdv = {
        "type": "rdv",
        "titre": "Dentiste",
        "date": jeudi,
        "heure_debut": "08:00",
        "heure_fin": "09:00",
    }
    _lire([rdv], maintenant=dt.datetime(2026, 12, 15, 9, 0, tzinfo=dt.UTC))
    with db_session() as conn:
        plan = [tuple(r) for r in conn.execute(
            "SELECT debut, fin FROM plan_creneaux WHERE date = ? AND statut = 'prevu'", (jeudi,))]  # fmt: skip
    assert plan and all(debut >= "09:10" for debut, _ in plan)  # la session évite le dentiste
    (n,) = _notifs()
    assert n["titre"] == "RDV ajouté : Dentiste"
