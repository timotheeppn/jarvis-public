"""Comptes bancaires reliés par Enable Banking (open banking PSD2), en **lecture seule**.

Enable Banking est un agrégateur agréé : gratuit pour un usage personnel (seulement les comptes
qu'on relie soi-même). Jarvis lit soldes et transactions, jamais il ne fait de virement.
Mise en place : `docs/banque.md`.

Parcours :
1. `connecter(banque, pays)` demande à Enable Banking l'adresse de la banque (POST /auth) ;
   l'utilisateur s'y identifie et accepte le partage ;
2. la banque renvoie sur la page Finances avec `code` et `state` : `finir_connexion` ouvre la
   session (POST /sessions) et enregistre les comptes ;
3. `relever()` (deux fois par jour en tâche de fond, ou bouton « Relever ») lit soldes et
   transactions comptabilisées (BOOK). Les totaux du mois (débits = dépenses, crédits = revenus)
   alimentent le budget (src/services/budget.py) ; une opération qui n'est ni l'un ni l'autre
   (virement vers un livret…) se marque « ignorée ». Le tri des achats par catégorie n'est pas
   refait ici (choix du 22/12/2026 : l'appli Bankin' le fait déjà).

Réglages (`~/.config/jarvis/secrets.env`) : `BANQUE_APPLICATION` (identifiant de l'application,
Control Panel d'Enable Banking), `BANQUE_CLE` (clé privée RSA, défaut
`~/.config/jarvis/enablebanking.pem`), `BANQUE_REDIRECTION` (adresse https de la page Finances,
déclarée dans l'application). La clé ne sort jamais de la machine : chaque appel est signé ici
(JWT RS256 par `openssl`, sans dépendance).
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import logging
import os
import re
import secrets
import subprocess
import threading
import unicodedata
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests

from src.config import get_secret
from src.core.tz import now_local
from src.database.connection import db_session
from src.repositories import banque as depot

log = logging.getLogger(__name__)

API = "https://api.enablebanking.com"
JOURS_PREMIERE_RELEVE = 90  # historique lu à la première relève d'un compte
JOURS_RECOUVREMENT = 7  # relèves suivantes : on relit la dernière semaine (opérations tardives)
VALIDITE_JOURS = 180  # consentement demandé (la banque peut imposer moins)
RELEVE_RECENTE_MIN = 15  # relève demandée dans la discussion : pas deux fois de suite
DUREE_JWT_S = 3600  # Enable Banking refuse plus de 24 h

_releve = threading.Lock()
_arret = threading.Event()


class BanqueNonConfiguree(RuntimeError):
    """Réglages BANQUE_* absents : rien n'est appelé."""


class BanqueErreur(RuntimeError):
    """Refus ou panne d'Enable Banking ou de la banque, avec un message lisible."""


class ReleveEnCours(RuntimeError):
    pass


# ── Réglages et signature ─────────────────────────────────────────────────────


def _reglages() -> tuple[str, Path, str]:
    application = get_secret("banque", "application")
    cle = Path(
        get_secret("banque", "cle", str(Path.home() / ".config" / "jarvis" / "enablebanking.pem"))
    ).expanduser()
    redirection = get_secret("banque", "redirection")
    if not application or not redirection or not cle.is_file():
        raise BanqueNonConfiguree(
            "Banque non configurée : BANQUE_APPLICATION, BANQUE_REDIRECTION et la clé privée "
            "(BANQUE_CLE) sont nécessaires, voir docs/banque.md."
        )
    return application, cle, redirection


def configuree() -> bool:
    try:
        _reglages()
    except BanqueNonConfiguree:
        return False
    return True


def _b64(donnees: bytes) -> str:
    return base64.urlsafe_b64encode(donnees).rstrip(b"=").decode()


def jeton(application: str, cle: Path, maintenant: int | None = None) -> str:
    """JWT RS256 attendu par Enable Banking (en-tête `kid` = identifiant de l'application)."""
    iat = int(dt.datetime.now(dt.UTC).timestamp()) if maintenant is None else maintenant
    entete = {"typ": "JWT", "alg": "RS256", "kid": application}
    corps = {
        "iss": "enablebanking.com",
        "aud": "api.enablebanking.com",
        "iat": iat,
        "exp": iat + DUREE_JWT_S,
    }
    a_signer = f"{_b64(json.dumps(entete).encode())}.{_b64(json.dumps(corps).encode())}"
    signature = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(cle)],
        input=a_signer.encode(),
        capture_output=True,
        check=True,
        timeout=10,
    ).stdout
    return f"{a_signer}.{_b64(signature)}"


def _http(methode: str, chemin: str, jeton_: str, **kw) -> requests.Response:
    """Seul point de sortie réseau (remplacé dans les tests)."""
    return requests.request(
        methode, API + chemin, headers={"Authorization": f"Bearer {jeton_}"}, timeout=30, **kw
    )


def _appel(methode: str, chemin: str, **kw) -> dict:
    application, cle, _ = _reglages()
    try:
        r = _http(methode, chemin, jeton(application, cle), **kw)
    except requests.RequestException as exc:
        raise BanqueErreur(f"Enable Banking ne répond pas ({exc.__class__.__name__}).") from exc
    if r.status_code >= 400:
        try:
            detail = r.json()
            message = detail.get("message") or detail.get("error") or ""
            code = detail.get("code") or ""
        except ValueError:
            message, code = r.text[:200], ""
        # Le message d'Enable Banking ne contient pas de données de compte : on le garde pour déboguer.
        log.warning(
            "Banque : %s %s → %s %s %s",
            methode,
            chemin.split("?")[0],
            r.status_code,
            code or "-",
            message or "-",
        )
        raise BanqueErreur(f"Enable Banking : {message or 'erreur'} ({code or r.status_code}).")
    return r.json() if r.content else {}


# ── Connexion ────────────────────────────────────────────────────────────────


def banques(pays: str = "FR") -> list[dict]:
    """Banques proposées pour un pays (comptes de particuliers, lecture des comptes)."""
    donnees = _appel(
        "GET", "/aspsps", params={"country": pays, "psu_type": "personal", "service": "AIS"}
    )
    return sorted(
        ({"nom": a["name"], "pays": a["country"]} for a in donnees.get("aspsps", [])),
        key=lambda b: b["nom"].lower(),
    )


def connecter(banque: str, pays: str, maintenant: dt.datetime | None = None) -> str:
    """Adresse de la banque où donner son accord ; la tentative est notée pour le retour."""
    _, _, redirection = _reglages()
    etat = secrets.token_urlsafe(24)
    fin = (maintenant or dt.datetime.now(dt.UTC)) + dt.timedelta(days=VALIDITE_JOURS)
    reponse = _appel(
        "POST",
        "/auth",
        json={
            "access": {"valid_until": fin.isoformat(timespec="seconds")},
            "aspsp": {"name": banque, "country": pays},
            "state": etat,
            "redirect_url": redirection,
            "psu_type": "personal",
            "language": "fr",
        },
    )
    with db_session() as conn:
        depot.oublier_tentatives(conn)
        depot.nouvelle_connexion(conn, banque, pays, etat)
    log.info("Banque : connexion demandée à %s (%s)", banque, pays)
    return reponse["url"]


def finir_connexion(code: str, etat: str) -> dict:
    """Retour de la banque : ouvre la session et enregistre les comptes, puis une première relève."""
    with db_session() as conn:
        tentative = depot.connexion_par_etat(conn, etat)
    if tentative is None:
        raise BanqueErreur(
            "Retour de banque inconnu : relance la connexion depuis la page Finances."
        )
    if tentative["session_id"]:
        return etat_banque()  # page rechargée : déjà fait
    session = _appel("POST", "/sessions", json={"code": code})
    comptes = _comptes_lisibles(session)
    log.info(
        "Banque : %s reliée, %d compte(s) sur %d lisibles",
        tentative["banque"],
        len(comptes),
        len(session.get("accounts") or []),
    )
    with db_session() as conn:
        depot.autoriser(
            conn, tentative["id"], session["session_id"], session["access"]["valid_until"]
        )
        for compte in comptes:
            iban = (compte.get("account_id") or {}).get("iban") or ""
            depot.enregistrer_compte(
                conn,
                compte.get("identification_hash") or compte["uid"],
                compte["uid"],
                tentative["id"],
                compte.get("name") or compte.get("product") or f"Compte {iban[-4:]}".strip(),
                iban[-4:] or None,
                compte.get("currency") or "EUR",
            )
    try:
        relever()
    except (BanqueErreur, ReleveEnCours) as exc:
        log.warning("Banque : première relève impossible (%s)", exc)
    return etat_banque()


def _comptes_lisibles(session: dict) -> list[dict]:
    """Comptes de la session qui ont un `uid`. Enable Banking ne le donne pas toujours dans la
    réponse de POST /sessions (« can be not set » : compte bloqué, fermé, ou que la banque ne laisse
    pas lire) ; on le cherche alors dans GET /sessions/{id} par `identification_hash`, sinon le
    compte est ignoré (et noté dans le journal, sans IBAN)."""
    comptes = [dict(c) for c in session.get("accounts") or []]
    if all(c.get("uid") for c in comptes):
        return comptes
    try:
        detail = _appel("GET", f"/sessions/{session['session_id']}")
        par_empreinte = {
            a.get("identification_hash"): a.get("uid")
            for a in detail.get("accounts_data") or []
            if a.get("uid")
        }
    except BanqueErreur:
        par_empreinte = {}
    lisibles = []
    for c in comptes:
        c["uid"] = c.get("uid") or par_empreinte.get(c.get("identification_hash"))
        if c["uid"]:
            lisibles.append(c)
        else:
            log.warning(
                "Banque : compte « %s » ignoré, la banque ne le rend pas lisible (pas d'uid)",
                c.get("name") or c.get("product") or c.get("cash_account_type") or "sans nom",
            )
    return lisibles


def deconnecter(connexion_id: int) -> dict:
    """Retire le consentement (chez Enable Banking si possible) ; les transactions déjà lues restent."""
    with db_session() as conn:
        c = depot.connexion(conn, connexion_id)
    if c is None:
        raise LookupError(connexion_id)
    if c["session_id"]:
        try:
            _appel("DELETE", f"/sessions/{c['session_id']}")
        except BanqueErreur as exc:  # déjà expirée côté banque : on oublie quand même
            log.warning("Banque : fermeture de session refusée (%s)", exc)
    with db_session() as conn:
        depot.supprimer_connexion(conn, connexion_id)
    return etat_banque()


# ── Relève ───────────────────────────────────────────────────────────────────


def en_centimes(montant: str | int | float) -> int:
    """« -12.34 » → -1234, par Decimal : jamais de float pour l'argent."""
    try:
        return int((Decimal(str(montant)) * 100).quantize(Decimal(1)))
    except InvalidOperation as exc:
        raise BanqueErreur(f"Montant illisible : {montant!r}") from exc


def centimes(montant: str | int | float, indicateur: str) -> int:
    """Montant d'une transaction, signé par son sens : « 12.34 » + DBIT → -1234."""
    valeur = abs(en_centimes(montant))
    return -valeur if indicateur == "DBIT" else valeur


def marchand(libelle: str) -> str:
    """Clé de rapprochement : « CB CARREFOUR 12/12 PARIS 15 » → « carrefour paris »."""
    texte = unicodedata.normalize("NFKD", libelle).encode("ascii", "ignore").decode().lower()
    texte = re.sub(r"\b(cb|carte|paiement|prlv|sepa|vir|virement|achat|du|le|x?\d+)\b", " ", texte)
    mots = re.findall(r"[a-z]{2,}", texte)
    return " ".join(mots[:2]) or "inconnu"


def _libelle(t: dict) -> str:
    morceaux = [
        (t.get("creditor") or {}).get("name")
        if t.get("credit_debit_indicator") == "DBIT"
        else (t.get("debtor") or {}).get("name"),
        " ".join(t.get("remittance_information") or []),
    ]
    texte = " · ".join(m.strip() for m in morceaux if m and m.strip())
    return (texte or (t.get("bank_transaction_code") or {}).get("description") or "Opération")[:200]


def _reference(t: dict, vues: Counter) -> str:
    if t.get("entry_reference"):
        return str(t["entry_reference"])
    # Sans référence de la banque : empreinte, et son rang pour deux achats identiques le même jour.
    base = f"{t.get('booking_date')}|{t['transaction_amount']['amount']}|{t.get('credit_debit_indicator')}|{_libelle(t)}"
    vues[base] += 1
    return "h:" + hashlib.sha256(f"{base}|{vues[base]}".encode()).hexdigest()[:32]


def _transactions(uid: str, depuis: dt.date) -> list[dict]:
    """Transactions comptabilisées depuis `depuis`, toutes pages lues."""
    tout: list[dict] = []
    params: dict = {"date_from": depuis.isoformat(), "transaction_status": "BOOK"}
    for _ in range(50):  # garde-fou : 50 pages au plus
        page = _appel("GET", f"/accounts/{uid}/transactions", params=params)
        tout += page.get("transactions", [])
        if not page.get("continuation_key"):
            break
        params = {**params, "continuation_key": page["continuation_key"]}
    return tout


def _solde(uid: str) -> int | None:
    soldes = _appel("GET", f"/accounts/{uid}/balances").get("balances", [])
    prefere = ("CLBD", "ITAV", "CLAV", "ITBD", "XPCD", "OTHR")
    soldes.sort(
        key=lambda s: prefere.index(s["balance_type"]) if s.get("balance_type") in prefere else 99
    )
    return en_centimes(soldes[0]["balance_amount"]["amount"]) if soldes else None


def _ranger(conn, compte_id: int, transactions: list[dict], bilan: Counter) -> None:
    vues: Counter = Counter()
    for t in transactions:
        if t.get("status", "BOOK") != "BOOK":
            continue
        montant = centimes(t["transaction_amount"]["amount"], t.get("credit_debit_indicator", ""))
        date = t.get("booking_date") or t.get("value_date") or t.get("transaction_date")
        if not date or montant == 0:
            continue
        libelle = _libelle(t)
        cle = marchand(libelle)
        if depot.ajouter_transaction(
            conn, compte_id, _reference(t, vues), date, montant, libelle, cle
        ):
            bilan["nouvelles"] += 1


def relever(maintenant: dt.datetime | None = None) -> Counter:
    """Soldes et transactions de tous les comptes reliés. Une connexion en panne n'arrête pas
    les autres ; son erreur est notée et affichée. Une seule relève à la fois."""
    _reglages()
    if not _releve.acquire(blocking=False):
        raise ReleveEnCours("Une relève bancaire est déjà en cours.")
    try:
        ici = maintenant or now_local()
        bilan: Counter = Counter()
        with db_session() as conn:
            liste = depot.connexions(conn)
        for c in liste:
            try:
                with db_session() as conn:
                    comptes = depot.comptes_de(conn, c["id"])
                for compte in comptes:
                    with db_session() as conn:
                        derniere = depot.derniere_date(conn, compte["id"])
                    depuis = (
                        dt.date.fromisoformat(derniere) - dt.timedelta(days=JOURS_RECOUVREMENT)
                        if derniere
                        else ici.date() - dt.timedelta(days=JOURS_PREMIERE_RELEVE)
                    )
                    transactions = _transactions(compte["uid"], depuis)  # réseau hors transaction
                    solde = _solde(compte["uid"])
                    with db_session() as conn:
                        _ranger(conn, compte["id"], transactions, bilan)
                        if solde is not None:
                            depot.noter_solde(
                                conn, compte["id"], solde, ici.isoformat(timespec="minutes")
                            )
                with db_session() as conn:
                    depot.noter_releve(conn, c["id"], ici.isoformat(timespec="minutes"), None)
                log.info("Banque : relève de %s, %d compte(s)", c["banque"], len(comptes))
            except BanqueErreur as exc:
                bilan["connexions_en_echec"] += 1
                with db_session() as conn:
                    depot.noter_releve(conn, c["id"], "", str(exc))
                log.warning("Banque : relève de %s impossible (%s)", c["banque"], exc)
        log.info("Banque : relève finie %s", dict(bilan))
        return bilan
    finally:
        _releve.release()


def relever_bientot(conn, maintenant: dt.datetime) -> str:
    """Relève demandée dans la discussion, faite en arrière-plan (la banque répond lentement).
    Renvoie « lancee », « recente » (moins d'un quart d'heure) ou « aucune » banque reliée."""
    connexions = depot.connexions(conn) if configuree() else []
    if not connexions:
        return "aucune"
    limite = (maintenant - dt.timedelta(minutes=RELEVE_RECENTE_MIN)).strftime("%Y-%m-%dT%H:%M")
    if all((c["releve_le"] or "")[:16] > limite for c in connexions):
        return "recente"

    def releve() -> None:
        try:
            relever()
        except ReleveEnCours:
            pass  # celle qui tourne déjà suffit
        except Exception as exc:  # réseau, base occupée : la prochaine relève prendra le relais
            log.warning("Banque : relève impossible (%s)", exc.__class__.__name__)

    threading.Thread(target=releve, name="banque-discussion", daemon=True).start()
    return "lancee"


# ── Classement et état ───────────────────────────────────────────────────────


def ignorer(transaction_id: int, ignoree: bool = True) -> None:
    """Ni dépense ni revenu (virement entre ses comptes, vers un livret, remboursement…), ou
    l'inverse pour revenir en arrière. LookupError si l'opération n'existe pas."""
    with db_session() as conn:
        if not depot.ignorer(conn, transaction_id, ignoree):
            raise LookupError(transaction_id)


def etat_banque() -> dict:
    """Ce que montre la page Finances : réglages, connexions et comptes (avec leur solde)."""
    if not configuree():
        return {"configuree": False, "connexions": [], "comptes": []}
    with db_session() as conn:
        connexions = [
            {k: v for k, v in c.items() if k != "session_id"} for c in depot.connexions(conn)
        ]
        return {
            "configuree": True,
            "connexions": connexions,
            "comptes": depot.comptes(conn),
        }


# ── Tâche de fond ────────────────────────────────────────────────────────────


def demarrer(intervalle: float = 12 * 3600) -> bool:
    """Relève deux fois par jour (les banques limitent les accès sans l'utilisateur, souvent à 4
    par jour). Lanceur seulement, et seulement si la banque est configurée."""
    if os.environ.get("JARVIS_QUOTIDIEN") != "1" or not configuree():
        return False
    _arret.clear()

    def boucle() -> None:
        _arret.wait(60)  # laisse l'API finir de démarrer
        while not _arret.is_set():
            try:
                bilan = relever()
                if bilan:
                    log.info("Banque : %s", dict(bilan))
            except Exception as exc:  # réseau, banque, base occupée : nouvel essai plus tard
                log.warning("Banque : relève impossible (%s)", exc.__class__.__name__)
            _arret.wait(intervalle)

    threading.Thread(target=boucle, name="banque", daemon=True).start()
    return True


def arreter() -> None:
    _arret.set()
