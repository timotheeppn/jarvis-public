"""Boîte Gmail → Jarvis : agenda, emploi du temps et tâches à jour, nouvelles de GitHub et de
healthchecks.io.

Toutes les 10 min (lanceur seulement), Jarvis relit en IMAP les mails des 2 derniers jours, en
lecture seule : rien n'est marqué lu ni déplacé dans Gmail. Chaque mail n'est traité qu'une fois
(table `mails_traites`, par Message-ID).

- Invitation jointe (.ics) : ses événements à venir deviennent des rendez-vous, sans IA.
- Mail qui parle d'un rendez-vous, d'un cours, d'un paiement ou d'un document à fournir
  (mots-clés, hors newsletters sauf sujet d'alerte : « paiement refusé », « relance »…) : Claude
  dit ce qu'il change (`src/cerveau/mails.py`), au plus `APPELS_IA_MAX` appels par relève :
  rendez-vous à ajouter, rendez-vous ou cours déplacé ou annulé, tâche (« Régulariser le paiement
  Free », « Fournir l'attestation à la CAF »). Les modifications et les tâches passent par les
  actions de la discussion (`discussion.executer`) ; le plan d'un jour touché est refait.
- Chaque changement donne une notification. Celle d'un rendez-vous ajouté permet de l'annuler
  (il est alors retiré de Jarvis et de l'agenda) ; le reste se corrige dans la discussion.
- GitHub (notifications@github.com) : une notification par mail, avec le lien.
- Convocation aux examens (UTC) : chaque examen va sur la page École (UV, heure, salle), sans IA ;
  un mail d'enseignant qui annonce un examen passe par Claude, qui donne l'UV.
- healthchecks.io : une notification quand le serveur tombe ou revient, une seule par état.

Réglages (secrets.env) : `MAILS_UTILISATEUR` (adresse Gmail), `MAILS_MOT_DE_PASSE` (mot de passe
d'application Google, pas celui du compte), puis `MAILS_UTILISATEUR_2` / `MAILS_MOT_DE_PASSE_2`…
pour d'autres boîtes (5 au plus), `MAILS_HOTE` (défaut imap.gmail.com).
Les notifications sont lues par l'iPhone (Scriptable) : `scripts/scriptable/jarvis-notifications.js`.
"""

from __future__ import annotations

import datetime as dt
import email
import email.policy
import hashlib
import html
import imaplib
import logging
import os
import re
import threading
from collections import Counter
from email.utils import parseaddr, parsedate_to_datetime

from src.cerveau import discussion, ia
from src.cerveau import mails as cerveau_mails
from src.cerveau.analyse import sans_accents
from src.cerveau.discussion import jour_en_clair
from src.config import get_secret
from src.core.tz import now_local, tz
from src.database.connection import db_session
from src.repositories import notifications as depot
from src.services import agenda, journee

log = logging.getLogger(__name__)

JOURS_RELUS = 2
APPELS_IA_MAX = 10  # appels à Claude par relève ; le reste attend la suivante
MAILS_MAX = 100  # mails lus par relève (le premier passage peut en trouver beaucoup)
HEALTHCHECKS_FRAIS = dt.timedelta(hours=1)  # une alerte plus vieille n'apprend plus rien
TAILLE_LUE = 2_000_000  # octets lus par mail : les grosses pièces jointes sont coupées
_MOIS_IMAP = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_A_LIRE = re.compile(
    r"\b(rendez-vous|rdv|reunion|convocation|convoque|entretien|consultation|soutenance|"
    r"examen|visio|visioconference|rencontre|creneau|reservation|invitation|meeting|"
    r"appointment|interview|exam|final|finaux|partiel|median|oral|"
    r"cours|td|tp|amphi|salle|deplace|annule|reporte|decale|"
    r"paiement|prelevement|impaye|regularis\w*|relance|echeance|"
    r"justificatifs?|pieces?|documents?|attestation|dossier|fournir|transmettre|"
    r"caf|cpam|ameli|urssaf|impots)\b"
)
# Sujet d'alerte : lu même dans un envoi en nombre (les services envoient leurs relances ainsi).
_ALERTE = re.compile(
    r"\b(paiement|prelevement)s? (refuse|rejete|echoue|en echec|impossible)|impaye|regularis|"
    r"relance|action requise|document manquant|piece manquante|justificatif"
)
# Liste de diffusion d'une UV (« [ai05] Examen final ») : un envoi en nombre à lire quand même.
_LISTE_UV = re.compile(r"^\s*(?:(?:re|tr|fwd?)\s*:\s*)*\[[a-z]{2}\d{2}\]", re.I)
# Mails de sécurité de GitHub (codes, connexions) : jamais affichés sur un widget.
_GITHUB_SECURITE = re.compile(r"verification code|code de v[ée]rification|sign-in|new device", re.I)
# Convocation aux examens (ENT de l'UTC) : « AI05 : le 06/01/2027 de 14:00 à 15:30, salle BF A 500, place 20 »
_CONVOCATION = re.compile(
    r"\b(?P<uv>[A-Z]{2}\d{2})\s*:\s*le\s+(?P<j>\d{2})/(?P<m>\d{2})/(?P<a>\d{4})\s+"
    r"de\s+(?P<debut>\d{2}:\d{2})\s+à\s+(?P<fin>\d{2}:\d{2})(?:\s*,\s*(?P<lieu>[^\n]+))?"
)
_LIEN_GITHUB = re.compile(r"https://github\.com/[^\s<>\"')\]]+")

_arret = threading.Event()
_releve = threading.Lock()  # une seule relève à la fois (tâche de fond ou bouton « Relever »)


class ReleveEnCours(RuntimeError):
    """Une autre relève tourne déjà : la lancer aussi traiterait deux fois les mêmes mails."""


class MailsNonConfigures(RuntimeError):
    """MAILS_UTILISATEUR ou MAILS_MOT_DE_PASSE manquant."""


COMPTES_MAX = 5


def comptes() -> list[tuple[str, str]]:
    """(adresse, mot de passe d'application) : MAILS_UTILISATEUR / MAILS_MOT_DE_PASSE, puis
    MAILS_UTILISATEUR_2 / MAILS_MOT_DE_PASSE_2, et ainsi de suite jusqu'à 5 boîtes."""
    trouves = []
    for n in range(1, COMPTES_MAX + 1):
        suffixe = "" if n == 1 else f"_{n}"
        adresse = get_secret("mails", f"utilisateur{suffixe}").strip()
        mot_de_passe = get_secret("mails", f"mot_de_passe{suffixe}").strip()
        if adresse and mot_de_passe:
            trouves.append((adresse, mot_de_passe))
    return trouves


def configures() -> bool:
    return bool(comptes())


# ── Lecture d'un mail (pur, testé sans réseau) ────────────────────────────────


def _sans_html(texte: str) -> str:
    texte = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", texte)
    texte = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", texte)
    texte = html.unescape(re.sub(r"<[^>]+>", " ", texte))
    return "\n".join(" ".join(ligne.split()) for ligne in texte.splitlines() if ligne.strip())


def _date_mail(entete) -> dt.datetime | None:
    """Date d'envoi du mail (avec fuseau), ou None si absente ou illisible."""
    try:
        date = parsedate_to_datetime(str(entete)) if entete else None
    except (TypeError, ValueError):
        return None
    return date if date is None or date.tzinfo else date.replace(tzinfo=dt.UTC)


def lire_mail(brut: bytes) -> dict:
    """Expéditeur, sujet, texte (le texte brut, sinon le HTML nettoyé), invitations .ics, et si
    c'est un envoi en nombre (newsletter : en-tête List-Unsubscribe ou List-Id)."""
    msg = email.message_from_bytes(brut, policy=email.policy.default)
    texte, page, invitations = "", "", []
    for partie in msg.walk():
        if partie.is_multipart():
            continue
        genre = partie.get_content_type()
        nom = (partie.get_filename() or "").lower()
        try:
            contenu = partie.get_content()
        except (LookupError, ValueError):  # jeu de caractères inconnu, encodage cassé
            continue
        if isinstance(contenu, bytes):
            contenu = contenu.decode("utf-8", "replace") if nom.endswith(".ics") else ""
        if genre == "text/calendar" or nom.endswith(".ics"):
            invitations.append(contenu)
        elif partie.get_content_disposition() == "attachment":
            continue
        elif genre == "text/plain" and not texte:
            texte = contenu
        elif genre == "text/html" and not page:
            page = contenu
    expediteur = " ".join(str(msg["From"] or "").split())
    return {
        "expediteur": expediteur,
        "adresse": parseaddr(expediteur)[1].lower(),
        "sujet": " ".join(str(msg["Subject"] or "").split()),
        "texte": (texte.strip() or _sans_html(page))[:50_000],
        "invitations": invitations,
        "en_nombre": bool(msg["List-Unsubscribe"] or msg["List-Id"]),
        "recu_le": _date_mail(msg["Date"]),
    }


def classer(mail: dict) -> str | None:
    """github, healthchecks, examens (convocation), invitation, a_lire (à faire lire par Claude)
    ou None (rien à faire)."""
    adresse = mail["adresse"]
    if adresse.endswith("@github.com"):
        return None if _GITHUB_SECURITE.search(mail["sujet"]) else "github"
    if adresse.endswith(("@healthchecks.io", ".healthchecks.io")):
        return "healthchecks"
    if _CONVOCATION.search(mail["texte"]):
        return "examens"
    if mail["invitations"]:
        return "invitation"
    sujet = sans_accents(mail["sujet"])
    lisible = not mail["en_nombre"] or _LISTE_UV.search(mail["sujet"]) or _ALERTE.search(sujet)
    if lisible and _A_LIRE.search(sans_accents(f"{mail['sujet']}\n{mail['texte'][:3000]}")):
        return "a_lire"
    return None


def etat_healthchecks(sujet: str) -> str | None:
    """« panne » ou « retour » d'après le sujet (« DOWN | jarvis », « The check is UP »…)."""
    if re.search(r"\bdown\b", sujet, re.I):
        return "panne"
    if re.search(r"\bup\b", sujet, re.I):
        return "retour"
    return None


def examens_de_convocation(mail: dict, ref: dt.date) -> list[dict]:
    """Examens à venir d'une convocation : UV, date, heures, salle (et place)."""
    examens = []
    for m in _CONVOCATION.finditer(mail["texte"]):
        try:
            date = dt.date(int(m["a"]), int(m["m"]), int(m["j"]))
        except ValueError:
            continue
        if date < ref:
            continue
        lieu = " ".join((m["lieu"] or "").split()).removeprefix("salle ").strip(" .") or None
        examens.append(
            {"uv": m["uv"], "date": date.isoformat(), "heure_debut": m["debut"],
             "heure_fin": m["fin"], "lieu": lieu}
        )  # fmt: skip
    return examens[:20]


def rdv_des_invitations(mail: dict, ref: dt.date) -> list[dict]:
    """Événements à venir des invitations jointes (annulations exclues), 3 au plus."""
    rdvs = []
    for invitation in mail["invitations"]:
        if re.search(r"(?im)^METHOD:CANCEL", invitation):
            continue
        for ev in agenda.lire_vevents(invitation, tz()):
            date = ev["debut"][:10]
            if date < ref.isoformat():
                continue
            avec_heure = not ev["journee"]
            debut = ev["debut"][11:16] if avec_heure else None
            fin = ev["fin"][11:16] if avec_heure and ev["fin"][:10] == date else None
            rdvs.append(
                {
                    "titre": ev["titre"][:120],
                    "date": date,
                    "heure_debut": debut,
                    "heure_fin": fin if fin and debut and fin > debut else None,
                    "lieu": ev["lieu"],
                }
            )
    return rdvs[:3]


# ── Effets en base ────────────────────────────────────────────────────────────


def _horaire(rdv: dict) -> str:
    if not rdv["heure_debut"]:
        return "toute la journée"
    return f"{rdv['heure_debut']}–{rdv['heure_fin']}" if rdv["heure_fin"] else rdv["heure_debut"]


def ajouter_rdv(conn, rdv: dict, mail: dict, ref: dt.date) -> bool:
    """Rendez-vous dans Jarvis (puis l'agenda) et sa notification. False s'il existait déjà."""
    deja = conn.execute(
        "SELECT 1 FROM rendez_vous WHERE date = ? AND heure_debut IS ? AND lower(titre) = lower(?)",
        (rdv["date"], rdv["heure_debut"], rdv["titre"]),
    ).fetchone()
    if deja:
        return False
    description = f"Ajouté depuis le mail « {mail['sujet'][:150]} » de {mail['adresse']}"
    if rdv["lieu"]:
        description = f"Lieu : {rdv['lieu']}\n{description}"
    rdv_id = conn.execute(
        "INSERT INTO rendez_vous (titre, date, heure_debut, heure_fin, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (rdv["titre"], rdv["date"], rdv["heure_debut"], rdv["heure_fin"], description),
    ).lastrowid
    quand = f"{jour_en_clair(dt.date.fromisoformat(rdv['date']), ref)}, {_horaire(rdv)}"
    lieu = f" · {rdv['lieu']}" if rdv["lieu"] else ""
    depot.ajouter(
        conn,
        "rdv",
        f"RDV ajouté : {rdv['titre']}",
        f"{quand}{lieu} (mail de {mail['adresse']})",
        rdv_id=rdv_id,
    )
    return True


def ajouter_examen(conn, examen: dict, ref: dt.date) -> bool:
    """Examen sur la page École (rattaché au cours de l'UV s'il existe) et sa notification.
    False si un examen de cette UV est déjà prévu ce jour-là."""
    uv = examen["uv"].upper()
    cours = conn.execute(
        "SELECT id FROM cours_ecole WHERE upper(code) = ? AND semestre IS NOT NULL "
        "ORDER BY en_cours DESC, id DESC LIMIT 1",
        (uv,),
    ).fetchone()
    cours_id = cours[0] if cours else None
    deja = conn.execute(
        "SELECT 1 FROM taches WHERE genre = 'examen' AND substr(date_echeance, 1, 10) = ? "
        "AND (cours_id IS ? OR upper(titre) LIKE ?)",
        (examen["date"], cours_id if cours_id is not None else -1, f"%{uv}%"),
    ).fetchone()
    if deja:
        return False
    horaire = _horaire(examen)
    lieu = f", {examen['lieu']}" if examen["lieu"] else ""
    titre = f"Final {horaire}{lieu}" if cours_id else f"{uv} final {horaire}{lieu}"
    conn.execute(
        "INSERT INTO taches (titre, priorite, date_echeance, cours_id, genre) "
        "VALUES (?, 2, ?, ?, 'examen')",
        (titre[:200], examen["date"], cours_id),
    )
    quand = jour_en_clair(dt.date.fromisoformat(examen["date"]), ref)
    depot.ajouter(conn, "ecole", f"Examen ajouté : {uv}", f"{quand}, {horaire}{lieu}")
    return True


def traiter(
    conn,
    mail: dict,
    ref: dt.date,
    extraire=cerveau_mails.extraire,
    maintenant: dt.datetime | None = None,
) -> Counter:
    """Effets d'un mail. Une alerte healthchecks.io de plus d'une heure est ignorée : à la
    première relève, les pannes des jours passés ne deviennent pas des notifications. `bilan["ia"]` compte les appels à Claude. Lève IAIndisponible si Claude
    n'a pas répondu : le mail n'est alors pas marqué traité et sera relu à la relève suivante."""
    bilan: Counter = Counter()
    genre = classer(mail)
    if genre == "github":
        lien = _LIEN_GITHUB.search(mail["texte"])
        premiere = next((ligne for ligne in mail["texte"].splitlines() if ligne.strip()), "")
        depot.ajouter(
            conn, "github", mail["sujet"][:200] or "GitHub", premiere[:300] or None,
            lien[0] if lien else None,
        )  # fmt: skip
        bilan["github"] += 1
    elif genre == "healthchecks":
        etat = etat_healthchecks(mail["sujet"])
        titre = {"panne": "Serveur Jarvis en panne", "retour": "Serveur Jarvis de retour"}.get(
            etat or ""
        )
        maintenant = maintenant or dt.datetime.now(dt.UTC)
        recente = mail["recu_le"] is None or maintenant - mail["recu_le"] <= HEALTHCHECKS_FRAIS
        precedente = depot.derniere(conn, "healthchecks")
        if titre and recente and (precedente is None or precedente["titre"] != titre):
            depot.ajouter(conn, "healthchecks", titre, mail["sujet"][:200])
            bilan["healthchecks"] += 1
    elif genre == "examens":
        for examen in examens_de_convocation(mail, ref):
            bilan["examens"] += ajouter_examen(conn, examen, ref)
    elif genre == "invitation":
        for rdv in rdv_des_invitations(mail, ref):
            bilan["rdv"] += ajouter_rdv(conn, rdv, mail, ref)
    elif genre == "a_lire" and ia.programme() is not None:
        bilan["ia"] += 1
        local = maintenant.astimezone(tz()).replace(tzinfo=None) if maintenant else now_local()
        bilan += appliquer(conn, extraire(conn, mail, ref), mail, ref, local)
    return bilan


def appliquer(
    conn, actions: list[dict], mail: dict, ref: dt.date, maintenant: dt.datetime
) -> Counter:
    """Effets des actions lues par Claude dans un mail : rendez-vous et examens ajoutés ici,
    modifications et tâches par `discussion.executer` (qui refait le plan des jours touchés).
    Une notification par changement."""
    bilan: Counter = Counter()
    autres = []
    for a in actions:
        if a["type"] != "rdv":
            autres.append({**a, "source": f"mail de {mail['adresse']}",
                           "description": f"Depuis le mail « {mail['sujet'][:150]} » de {mail['adresse']}"})  # fmt: skip
        elif a["uv"]:  # examen d'une UV : page École, pas un simple rendez-vous
            bilan["examens"] += ajouter_examen(conn, a, ref)
        elif ajouter_rdv(conn, a, mail, ref):
            bilan["rdv"] += 1
            autres.append({"type": "replanifier", "date": a["date"]})  # si ce jour a un plan
    if not autres:
        return bilan
    autres = [a for a in autres if a["type"] != "replanifier" or _a_un_plan(conn, a["date"])]
    comptes = discussion.executer(
        conn, autres, ref, maintenant, lambda d: journee.evenements_du_jour(d)[0]
    )
    plan = " ".join(c.removeprefix("✓ ") for c in comptes if c.startswith("✓ Plan"))
    for compte in comptes:
        if not compte.startswith("✓ ") or compte.startswith("✓ Plan"):
            continue  # ✗ : rendez-vous ou cours introuvable, rien n'a changé
        quoi, _, detail = compte.removeprefix("✓ ").partition(" : ")
        source = "tache" if quoi.startswith("Tâche") else "rdv"
        bilan[source] += 1
        texte = f"{detail} (mail de {mail['adresse']})" + (f" {plan}" if plan else "")
        depot.ajouter(conn, source, quoi, texte[:500])
    return bilan


def _a_un_plan(conn, date: str) -> bool:
    return bool(
        conn.execute(
            "SELECT 1 FROM plan_creneaux WHERE date = ? AND statut = 'prevu'", (date,)
        ).fetchone()
    )


# ── Relève IMAP ───────────────────────────────────────────────────────────────


def _cle(entete: bytes, uid: bytes) -> str:
    """Message-ID du mail, ou à défaut une empreinte de ses en-têtes."""
    msg = email.message_from_bytes(entete, policy=email.policy.default)
    mid = " ".join(str(msg["Message-ID"] or "").split())
    return mid or "sans-id:" + hashlib.sha256(entete + uid).hexdigest()[:32]


def _uid(reponse: bytes) -> bytes | None:
    m = re.search(rb"UID (\d+)", reponse)
    return m[1] if m else None


def _relever_boite(
    hote: str, adresse: str, mot_de_passe: str, ref: dt.date, bilan: Counter
) -> None:
    """Une boîte : mails des derniers jours pas encore traités. Complète `bilan`."""
    depuis = ref - dt.timedelta(days=JOURS_RELUS)
    with imaplib.IMAP4_SSL(hote, timeout=30) as imap:
        imap.login(adresse, mot_de_passe)
        imap.select("INBOX", readonly=True)  # lecture seule : rien n'est marqué lu
        jour = f"{depuis.day:02d}-{_MOIS_IMAP[depuis.month - 1]}-{depuis.year}"
        _, donnees = imap.uid("search", None, "SINCE", jour)
        uids = (donnees[0] or b"").split()[-500:]
        cles: dict[bytes, str] = {}
        for i in range(0, len(uids), 100):
            _, reponse = imap.uid(
                "fetch", b",".join(uids[i : i + 100]), "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID)])"
            )
            for element in reponse:
                if isinstance(element, tuple) and (uid := _uid(element[0])):
                    cles[uid] = _cle(element[1], uid)
        with db_session() as conn:
            vus = depot.deja_traites(conn, list(cles.values()))
        nouveaux = [(uid, cle) for uid, cle in cles.items() if cle not in vus][:MAILS_MAX]
        for uid, cle in nouveaux:
            _, reponse = imap.uid("fetch", uid, f"(BODY.PEEK[]<0.{TAILLE_LUE}>)")
            brut = next((e[1] for e in reponse if isinstance(e, tuple)), None)
            if brut is None:
                continue
            mail = lire_mail(brut)
            if classer(mail) == "rdv" and bilan["ia"] >= APPELS_IA_MAX:
                bilan["en_attente"] += 1
                continue
            try:
                with db_session() as conn:
                    bilan.update(traiter(conn, mail, ref))
                    depot.marquer_traite(conn, cle)
            except ia.IAIndisponible as exc:
                bilan["ia"] += 1
                bilan["en_attente"] += 1
                log.warning("Mails : Claude n'a pas lu un mail (%s), nouvel essai plus tard", exc)
            bilan["lus"] += 1


def relever(maintenant: dt.datetime | None = None) -> Counter:
    """Lit les mails récents pas encore traités de chaque boîte et applique leurs effets.
    Une boîte injoignable n'empêche pas les autres ; si toutes échouent, l'erreur remonte.
    Un même mail reçu dans deux boîtes (même Message-ID) n'est traité qu'une fois.
    Une seule relève à la fois : ReleveEnCours si une autre tourne déjà."""
    boites = comptes()
    if not boites:
        raise MailsNonConfigures("MAILS_UTILISATEUR et MAILS_MOT_DE_PASSE manquent (secrets.env).")
    if not _releve.acquire(blocking=False):
        raise ReleveEnCours("Une relève des mails est déjà en cours.")
    try:
        return _relever(boites, maintenant)
    finally:
        _releve.release()


def _relever(boites: list[tuple[str, str]], maintenant: dt.datetime | None) -> Counter:
    ref = (maintenant or now_local()).date()
    hote = get_secret("mails", "hote", "imap.gmail.com")
    bilan: Counter = Counter()
    erreur: Exception | None = None
    for adresse, mot_de_passe in boites:
        try:
            _relever_boite(hote, adresse, mot_de_passe, ref, bilan)
        except (OSError, imaplib.IMAP4.error) as exc:
            erreur = exc
            bilan["boites_en_echec"] += 1
            log.warning("Mails : boîte %s injoignable (%s)", adresse, exc.__class__.__name__)
    if erreur is not None and bilan["boites_en_echec"] == len(boites):
        raise erreur
    if bilan["rdv"] or bilan["examens"]:
        agenda.signaler()
    return bilan


def demarrer(intervalle: float = 600) -> bool:
    """Relève toutes les 10 min. Lanceur seulement, et seulement si Gmail est configuré."""
    if os.environ.get("JARVIS_QUOTIDIEN") != "1" or not configures():
        return False
    _arret.clear()

    def boucle() -> None:
        while not _arret.is_set():
            try:
                bilan = relever()
                if bilan["rdv"] or bilan["examens"] or bilan["github"] or bilan["healthchecks"]:
                    log.info("Mails : %s", dict(bilan))
            except Exception as exc:  # réseau, Gmail, base occupée : nouvel essai dans 10 min
                log.warning("Mails : relève impossible (%s)", exc.__class__.__name__)
            _arret.wait(intervalle)

    threading.Thread(target=boucle, name="mails", daemon=True).start()
    return True


def arreter() -> None:
    _arret.set()


# ── Notifications (API) ───────────────────────────────────────────────────────


class NotificationIntrouvable(LookupError):
    pass


def notifications(non_lues: bool = False, limite: int = 30) -> dict:
    with db_session() as conn:
        return {
            "non_lues": depot.nombre_non_lues(conn),
            "notifications": depot.liste(conn, non_lues, limite),
        }


def marquer_lue(notif_id: int | None = None) -> int:
    with db_session() as conn:
        if notif_id is not None and depot.lire(conn, notif_id) is None:
            raise NotificationIntrouvable(notif_id)
        return depot.marquer_lue(conn, notif_id)


def annuler_rdv(notif_id: int) -> dict:
    """Retire le rendez-vous ajouté depuis un mail (Jarvis puis agenda) ; la notif le dit."""
    with db_session() as conn:
        notif = depot.lire(conn, notif_id)
        if notif is None or notif["rdv_id"] is None:
            raise NotificationIntrouvable(notif_id)
        conn.execute("DELETE FROM rendez_vous WHERE id = ?", (notif["rdv_id"],))
        depot.rdv_annule(conn, notif_id, f"Annulé. {notif['texte'] or ''}".strip())
        notif = depot.lire(conn, notif_id)
    agenda.signaler()
    return notif
