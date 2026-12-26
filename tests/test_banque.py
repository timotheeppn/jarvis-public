"""Banque (Enable Banking, lecture seule) : signature, connexion, relève, classement.

Aucun appel réseau : `banque._http` est remplacé par une fausse API Enable Banking.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import subprocess

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.routes import commun
from src.database.connection import db_session
from src.services import banque, budget

H = {"Authorization": "Bearer secret"}


class Reponse:
    def __init__(self, statut: int, donnees: dict):
        self.status_code = statut
        self._donnees = donnees
        self.content = json.dumps(donnees).encode()
        self.text = self.content.decode()

    def json(self):
        return self._donnees


class FausseApi:
    """Ce que répondrait Enable Banking, et les appels reçus."""

    def __init__(self):
        self.appels: list[tuple[str, str, dict]] = []
        self.comptes_session = [
            {
                "uid": "u1",
                "identification_hash": "h1",
                "name": "Compte courant",
                "account_id": {"iban": "FR7630003000000000000001234"},
                "currency": "EUR",
            }
        ]
        self.accounts_data: list[dict] = []
        self.transactions = [
            {"entry_reference": "r1", "transaction_amount": {"amount": "12.34", "currency": "EUR"},
             "credit_debit_indicator": "DBIT", "status": "BOOK", "booking_date": "2026-12-08",
             "creditor": {"name": "CARREFOUR"}, "remittance_information": ["CB CARREFOUR 08/12 PARIS"]},
            {"entry_reference": "r2", "transaction_amount": {"amount": "1500.00", "currency": "EUR"},
             "credit_debit_indicator": "CRDT", "status": "BOOK", "booking_date": "2026-12-01",
             "debtor": {"name": "EMPLOYEUR"}, "remittance_information": ["SALAIRE"]},
            {"entry_reference": "r3", "transaction_amount": {"amount": "5.00", "currency": "EUR"},
             "credit_debit_indicator": "DBIT", "status": "PDNG", "booking_date": "2026-12-09",
             "remittance_information": ["EN ATTENTE"]},
        ]  # fmt: skip

    def __call__(self, methode, chemin, jeton, **kw):
        assert jeton.count(".") == 2  # un JWT signé à chaque appel
        self.appels.append((methode, chemin, kw))
        if chemin == "/aspsps":
            return Reponse(
                200,
                {
                    "aspsps": [
                        {"name": "Banque Exemple", "country": "FR"},
                        {"name": "Néobanque", "country": "FR"},
                    ]
                },
            )
        if chemin == "/auth":
            return Reponse(200, {"url": "https://banque.exemple/accord", "authorization_id": "a1"})
        if chemin == "/sessions":
            if kw["json"]["code"] != "bon-code":
                return Reponse(
                    422, {"message": "Wrong authorization code", "code": "WRONG_AUTHORIZATION_CODE"}
                )
            return Reponse(200, {
                "session_id": "s1", "access": {"valid_until": "2027-06-20T00:00:00+00:00"},
                "accounts": self.comptes_session,
            })  # fmt: skip
        if chemin == "/sessions/s1" and methode == "GET":
            return Reponse(200, {"accounts": [a["uid"] for a in self.accounts_data],
                                 "accounts_data": self.accounts_data})  # fmt: skip
        if chemin == "/accounts/u1/transactions":
            return Reponse(200, {"transactions": self.transactions, "continuation_key": None})
        if chemin == "/accounts/u1/balances":
            return Reponse(
                200,
                {
                    "balances": [
                        {
                            "balance_type": "CLBD",
                            "balance_amount": {"amount": "-42.50", "currency": "EUR"},
                        }
                    ]
                },
            )
        if chemin == "/sessions/s1" and methode == "DELETE":
            return Reponse(200, {"message": "OK"})
        return Reponse(404, {"message": "Not found"})


@pytest.fixture
def cle(tmp_path):
    chemin = tmp_path / "cle.pem"
    subprocess.run(
        ["openssl", "genrsa", "-out", str(chemin), "2048"], check=True, capture_output=True
    )
    return chemin


@pytest.fixture
def api(db, cle, monkeypatch):
    monkeypatch.setenv("BANQUE_APPLICATION", "app-1")
    monkeypatch.setenv("BANQUE_CLE", str(cle))
    monkeypatch.setenv("BANQUE_REDIRECTION", "https://jarvis.exemple/finances")
    fausse = FausseApi()
    monkeypatch.setattr(banque, "_http", fausse)
    return fausse


@pytest.fixture
def client(api, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    monkeypatch.setattr(commun, "today_local", lambda: dt.date(2026, 12, 10))
    return TestClient(app)


def _b64(texte: str) -> bytes:
    return base64.urlsafe_b64decode(texte + "=" * (-len(texte) % 4))


def test_jeton_rs256_verifiable_avec_la_cle_publique(cle, tmp_path):
    jeton = banque.jeton("app-1", cle, maintenant=1_800_000_000)
    entete, corps, signature = jeton.split(".")
    assert json.loads(_b64(entete)) == {"typ": "JWT", "alg": "RS256", "kid": "app-1"}
    charge = json.loads(_b64(corps))
    assert charge["iss"] == "enablebanking.com" and charge["aud"] == "api.enablebanking.com"
    assert 0 < charge["exp"] - charge["iat"] <= 86400  # Enable Banking refuse plus de 24 h
    publique = tmp_path / "pub.pem"
    subprocess.run(
        ["openssl", "rsa", "-in", str(cle), "-pubout", "-out", str(publique)],
        check=True,
        capture_output=True,
    )
    (tmp_path / "sig").write_bytes(_b64(signature))
    verif = subprocess.run(
        [
            "openssl",
            "dgst",
            "-sha256",
            "-verify",
            str(publique),
            "-signature",
            str(tmp_path / "sig"),
        ],
        input=f"{entete}.{corps}".encode(),
        capture_output=True,
    )
    assert verif.returncode == 0, verif.stdout


def test_montants_en_centimes_sans_float():
    assert banque.centimes("12.34", "DBIT") == -1234
    assert banque.centimes("0.1", "CRDT") == 10
    assert banque.en_centimes("-42.50") == -4250
    assert banque.marchand("CB CARREFOUR 08/12 PARIS 15") == "carrefour paris"
    assert banque.marchand("PRLV SEPA Free Mobile") == "free mobile"


def test_sans_reglages_rien_n_est_appele(db, monkeypatch):
    for nom in ("BANQUE_APPLICATION", "BANQUE_CLE", "BANQUE_REDIRECTION"):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.setattr(banque, "_http", lambda *a, **k: pytest.fail("appel réseau"))
    assert banque.etat_banque()["configuree"] is False
    with pytest.raises(banque.BanqueNonConfiguree):
        banque.relever()


def test_connexion_puis_releve_sans_doublon(api):
    url = banque.connecter("Banque Exemple", "FR", dt.datetime(2026, 12, 10, tzinfo=dt.UTC))
    assert url == "https://banque.exemple/accord"
    corps = api.appels[-1][2]["json"]
    assert corps["aspsp"] == {"name": "Banque Exemple", "country": "FR"}
    assert (
        corps["redirect_url"] == "https://jarvis.exemple/finances"
        and corps["psu_type"] == "personal"
    )
    with pytest.raises(banque.BanqueErreur):
        banque.finir_connexion("bon-code", "etat-inconnu")
    etat = banque.finir_connexion("bon-code", corps["state"])  # relève aussitôt
    assert [c["banque"] for c in etat["connexions"]] == ["Banque Exemple"]
    compte = etat["comptes"][0]
    assert compte["iban_fin"] == "1234" and compte["solde_centimes"] == -4250
    # opérations comptabilisées seulement : le débit et le crédit, pas celle en attente
    mois = budget.tableau("2026-12", dt.date(2026, 12, 22))
    assert (mois["depense_totale_centimes"], mois["revenus_centimes"]) == (1234, 150000)
    assert banque.relever()["nouvelles"] == 0  # même référence : pas de doublon
    assert banque.finir_connexion("bon-code", corps["state"])[
        "comptes"
    ]  # retour rejoué : rien de cassé


def test_compte_sans_uid_retrouve_par_la_session_ou_ignore(api, caplog):
    """Cas réel (22/12/2026) : POST /sessions renvoie des comptes sans `uid`.
    Avant : NOT NULL constraint failed, erreur 500 et connexion perdue."""
    api.comptes_session = [
        {"uid": None, "identification_hash": "h1", "name": "Compte courant",
         "account_id": {"iban": "FR7630003000000000000001234"}, "currency": "EUR"},
        {"identification_hash": "h9", "name": "Livret fermé", "currency": "EUR"},
    ]  # fmt: skip
    api.accounts_data = [{"uid": "u1", "identification_hash": "h1"}]
    banque.connecter("Banque Exemple", "FR")
    etat_ = api.appels[-1][2]["json"]["state"]
    with caplog.at_level("INFO", logger="src.services.banque"):
        etat = banque.finir_connexion("bon-code", etat_)
    assert [c["nom"] for c in etat["comptes"]] == ["Compte courant"]  # uid retrouvé : relevé
    assert etat["comptes"][0]["solde_centimes"] == -4250
    assert etat["connexions"][0]["banque"] == "Banque Exemple"  # la connexion est gardée
    journal = caplog.text
    assert "« Livret fermé » ignoré" in journal and "1 compte(s) sur 2 lisibles" in journal
    assert "FR76" not in journal  # jamais d'IBAN dans le journal


def test_une_erreur_d_enable_banking_est_notee_dans_le_journal(api, caplog):
    banque.connecter("Banque Exemple", "FR")
    etat_ = api.appels[-1][2]["json"]["state"]
    with (
        caplog.at_level("WARNING", logger="src.services.banque"),
        pytest.raises(banque.BanqueErreur),
    ):
        banque.finir_connexion("mauvais-code", etat_)
    assert "POST /sessions → 422 WRONG_AUTHORIZATION_CODE Wrong authorization code" in caplog.text


def test_le_budget_du_mois_vient_de_la_banque(api):
    """Revenus = crédits, dépenses = débits (+ saisies) ; une opération ignorée ne compte pas."""
    banque.connecter("Néobanque", "FR")
    banque.finir_connexion("bon-code", api.appels[-1][2]["json"]["state"])
    t = budget.tableau("2026-12", dt.date(2026, 12, 10))
    assert (t["revenus_centimes"], t["depense_totale_centimes"]) == (150000, 1234)
    assert t["epargne_centimes"] == 150000 - 1234
    salaire = next(o for o in t["operations_banque"] if o["montant_centimes"] > 0)
    banque.ignorer(salaire["id"])  # par ex. un virement de son autre compte
    assert budget.tableau("2026-12", dt.date(2026, 12, 10))["revenus_centimes"] == 0
    banque.ignorer(salaire["id"], False)
    with pytest.raises(LookupError):
        banque.ignorer(999)
    # Projection : en janvier, sans revenus saisis, le salaire moyen des mois passés
    assert budget.revenus_mensuels(dt.date(2027, 1, 5)) == (150000, "moyenne banque sur 1 mois")


def test_une_seule_releve_a_la_fois(api):
    with banque._releve:
        with pytest.raises(banque.ReleveEnCours):
            banque.relever()


def test_api_banque(client, api):
    assert client.get("/api/v1/finances/banque", headers=H).json()["configuree"] is True
    noms = client.get("/api/v1/finances/banque/banques?pays=FR", headers=H).json()["banques"]
    assert [b["nom"] for b in noms] == ["Banque Exemple", "Néobanque"]
    r = client.post(
        "/api/v1/finances/banque/connexions", json={"banque": "Néobanque", "pays": "FR"}, headers=H
    )
    assert r.json() == {"url": "https://banque.exemple/accord"}
    etat_envoye = api.appels[-1][2]["json"]["state"]
    mauvais = client.post(
        "/api/v1/finances/banque/retour", json={"code": "faux", "etat": etat_envoye}, headers=H
    )
    assert mauvais.status_code == 502 and "WRONG_AUTHORIZATION_CODE" in mauvais.json()["detail"]
    etat = client.post(
        "/api/v1/finances/banque/retour", json={"code": "bon-code", "etat": etat_envoye}, headers=H
    ).json()
    assert etat["comptes"][0]["solde_centimes"] == -4250
    tid = client.get("/api/v1/finances?mois=2026-12", headers=H).json()["operations_banque"][0][
        "id"
    ]
    url = f"/api/v1/finances/banque/transactions/{tid}/ignorer?mois=2026-12"
    tableau = client.post(url, json={"ignoree": True}, headers=H).json()
    assert tableau["revenus_centimes"] == 0  # le salaire, plus grosse opération, ignoré
    ignorer_absent = "/api/v1/finances/banque/transactions/999/ignorer"
    assert client.post(ignorer_absent, json={}, headers=H).status_code == 404
    cid = etat["connexions"][0]["id"]
    assert (
        client.delete(f"/api/v1/finances/banque/connexions/{cid}", headers=H).json()["connexions"]
        == []
    )
    assert ("DELETE", "/sessions/s1", {}) in api.appels


def test_releve_demandee_dans_la_discussion(api, monkeypatch):
    lancees = []

    class Fil:
        def __init__(self, target, **_):
            self.target = target

        def start(self):
            lancees.append(self.target())

    monkeypatch.setattr(banque.threading, "Thread", Fil)
    midi = dt.datetime(2026, 12, 10, 12, 0)
    with db_session() as conn:
        assert banque.relever_bientot(conn, midi) == "aucune"
        conn.execute(
            "INSERT INTO banque_connexions (banque, pays, etat, session_id) "
            "VALUES ('Banque', 'FR', 'e', 's')"
        )
        conn.commit()
        monkeypatch.setattr(
            banque, "relever", lambda: (_ for _ in ()).throw(banque.ReleveEnCours("déjà"))
        )
        assert banque.relever_bientot(conn, midi) == "lancee" and len(lancees) == 1
        conn.execute("UPDATE banque_connexions SET releve_le = '2026-12-10T11:50+01:00'")
        assert banque.relever_bientot(conn, midi) == "recente" and len(lancees) == 1
        conn.execute("UPDATE banque_connexions SET releve_le = '2026-12-10T11:40+01:00'")
        assert banque.relever_bientot(conn, midi) == "lancee"
