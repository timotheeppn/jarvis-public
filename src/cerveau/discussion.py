"""Discussion avec Jarvis : actions demandées dans le chat, et historique des échanges.

Actions : Claude (src/cerveau/question.py) renvoie, en plus de sa réponse, ce que Tim lui demande
de faire (« j'ai un rdv médical à 16 h, mets à jour le planning ») :
- `rdv` → table `rendez_vous` (puis l'agenda, app Calendrier, à l'échange suivant) ;
- `tache` → table `taches` (page Objectifs) ; renvoyée avec une autre date, elle change d'échéance ;
- `modifier_rdv` → déplace (date, heures) ou supprime un rendez-vous par son `id` ; le plan des
  jours touchés est refait, et l'agenda suit à la synchronisation suivante ;
- `modifier_cours` → une séance de l'emploi du temps (par son jour et son heure prévus) : annulée,
  déplacée, changée de salle ou rétablie (`src/services/emploi_du_temps.py`) ; le plan suit ;
- `modifier_tache` → une tâche ouverte (par son `id`, montré à Claude) : nouvelle échéance,
  faite ou annulée ;
- `regrouper` → une pochette de révision (src/services/pochettes.py) : fichiers de cours, notes
  et échéances d'une matière, dans Base de connaissance › Pochettes ;
- `projet_financier` → un projet d'épargne de la page Finances (`src/services/epargne.py`) : créé
  avec son montant, sa date et son descriptif, ou complété s'il existe déjà (même nom ou `id`) ;
- `livret` → le solde d'un livret (`src/services/epargne.py`) : ajout, retrait ou nouveau solde ;
  puis `relever_comptes`, aussi demandable seule → soldes et opérations des comptes reliés, lus à
  la banque en arrière-plan (`src/services/banque.py`) : Jarvis ne les modifie jamais lui-même ;
- `creer_suivi`, `noter_suivi`, `arreter_suivi` → les champs que Tim invente (« suis mes cafés »,
  `src/services/suivis.py`) : page Journal pour les remplir, page Bilan pour les courbes ;
- `enregistrer_routine`, `gerer_routine` → ce que Jarvis fait seul à heure fixe
  (`src/services/routines.py`) ;
- `noter_fait`, `gerer_fait` → ce que Tim demande de retenir sur lui (`apprentissage.py`) ;
- `gerer_methode` → accepte, refuse ou oublie une façon de faire proposée, `demande_evolution` →
  note ce que Jarvis ne sait pas faire, pour Claude Code (`src/services/apprentissage.py`) ;
- `noter_revision` → le temps révisé pour une UV un jour donné ; le plan de révisions en tient
  compte (`src/services/revisions.py`) ;
- `changer_regle` → une règle que Tim peut régler (`src/cerveau/regles.py`, REGLAGES) ;
- `gerer_regle` → accepte ou refuse une règle proposée (`src/services/habitudes.py`) ;
- `replanifier` → le planificateur refait le plan de ce jour-là ;
- `mesure` → une valeur du journal (lever, coucher, poids, sommeil, écran) du jour donné ; un
  lever ou un coucher recalcule le sommeil ;
- `valider_note` → valide les propositions en attente de la note de ce jour-là (celles qui ont
  besoin d'une retouche restent à faire à la main).
Un rendez-vous ou un cours ajouté, déplacé ou annulé un jour qui a déjà un plan le fait refaire,
sans qu'il faille le demander. Les mails passent par les mêmes actions (`src/services/mails.py`).
Chaque action est vérifiée ici (date, heures, titre) ; une action déjà faite n'est pas refaite
(Claude voit les derniers échanges et pourrait la renvoyer).

Historique : chaque échange est ajouté au fichier Markdown du jour,
`<dossier Obsidian de Jarvis>/Discussions/AAAA-MM-JJ.md`, lisible tel quel dans Obsidian.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from collections.abc import Callable
from pathlib import Path

from src.cerveau import ia, regles, resume
from src.cerveau import service as note_svc
from src.repositories import journal as journal_repo
from src.repositories import objectifs as objectifs_repo
from src.services import agenda as agenda_svc
from src.services import (
    apprentissage,
    banque,
    emploi_du_temps,
    epargne,
    habitudes,
    plan_epargne,
    planificateur,
    pochettes,
    revisions,
    routines,
    suivis,
)
from src.services.budget import BudgetInvalide

TYPES = (
    "rdv",
    "modifier_rdv",
    "modifier_cours",
    "tache",
    "modifier_tache",
    "replanifier",
    "mesure",
    "valider_note",
    "regrouper",
    "projet_financier",
    "livret",
    "relever_comptes",
    "creer_suivi",
    "noter_suivi",
    "arreter_suivi",
    "enregistrer_routine",
    "gerer_routine",
    "gerer_methode",
    "demande_evolution",
    "noter_revision",
    "changer_regle",
    "noter_fait",
    "gerer_fait",
    "gerer_regle",
)
JOURS_MODIFIABLES = 14  # cours et rendez-vous montrés à Claude pour qu'il les modifie
_HEURE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
         "octobre", "novembre", "décembre")  # fmt: skip


def jour_en_clair(d: dt.date, aujourdhui: dt.date) -> str:
    if d == aujourdhui:
        return "aujourd'hui"
    if d == aujourdhui + dt.timedelta(days=1):
        return "demain"
    return f"{_JOURS[d.weekday()]} {d.day} {_MOIS[d.month - 1]}"


def _date(valeur: object) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(valeur or "")[:10])
    except ValueError:
        return None


def _heure(valeur: object) -> str | None:
    v = str(valeur or "").strip()
    if re.fullmatch(r"\d:\d\d", v):
        v = "0" + v
    return v if _HEURE.match(v) else None


def _plus(heure: str, minutes: int) -> str:
    m = min(int(heure[:2]) * 60 + int(heure[3:]) + minutes, 23 * 60 + 59)
    return f"{m // 60:02d}:{m % 60:02d}"


def executer(
    conn: sqlite3.Connection,
    actions: list[dict],
    jour: dt.date,
    maintenant: dt.datetime,
    evenements_du_jour: Callable[[dt.date], list[dict]],
    message: str = "",
) -> list[str]:
    """Fait les actions valides et renvoie une ligne de compte rendu par action (« ✓ … »).
    `message` : ce que Tim vient d'écrire ; sans lui, aucun livret n'est changé."""
    comptes: list[str] = []
    a_replanifier: set[dt.date] = set()
    change = relever = False
    for a in actions:
        type_, titre = a.get("type"), str(a.get("titre") or "").strip()[:200]
        d = _date(a.get("date")) or jour
        if type_ == "replanifier":
            if d >= jour:
                a_replanifier.add(d)
            continue
        if type_ == "mesure":
            compte = _mesure(conn, a, d, jour)
            if compte:
                comptes.append(compte)
                change = True
            continue
        if type_ == "valider_note":
            compte = _valider_note(conn, d, jour)
            if compte:
                comptes.append(compte)
                change = True
            continue
        if type_ == "regrouper":
            comptes.append(_regrouper(conn, titre, str(a.get("valeur") or "")))
            continue
        if type_ == "projet_financier":
            compte = _projet_financier(conn, a, titre, jour)
            if compte:
                comptes.append(compte)
            continue
        if type_ == "livret":
            compte = _livret(conn, a, titre, message, jour)
            relever = relever or compte.startswith("✓")
            comptes.append(compte)
            continue
        if type_ == "relever_comptes":
            relever = True
            continue
        if type_ in ("creer_suivi", "noter_suivi", "arreter_suivi"):
            compte = _suivi(conn, a, type_, titre, d, jour)
            if compte:
                comptes.append(compte)
            continue
        if type_ == "gerer_regle":
            comptes.append(_regle_proposee(conn, a))
            continue
        if type_ == "changer_regle":
            compte = _regle(conn, titre, str(a.get("valeur") or ""))
            if compte:
                comptes.append(compte)
            continue
        if type_ == "noter_revision":
            compte = _revision(conn, titre, d, str(a.get("valeur") or ""), jour)
            if compte:
                comptes.append(compte)
                change = True
            continue
        if type_ in ("enregistrer_routine", "gerer_routine"):
            compte = _routine(conn, a, type_, titre, maintenant)
            if compte:
                comptes.append(compte)
            continue
        if type_ in ("gerer_methode", "demande_evolution", "noter_fait", "gerer_fait"):
            compte = _apprentissage(conn, a, type_, titre, jour)
            if compte:
                comptes.append(compte)
            continue
        if type_ in ("modifier_rdv", "modifier_cours"):
            modifier = _modifier_rdv if type_ == "modifier_rdv" else _modifier_cours
            compte, jours = modifier(conn, a, jour)
            comptes.append(compte)
            if jours:
                change = True
                a_replanifier |= {j for j in jours if j >= jour and _a_un_plan(conn, j)}
            continue
        if type_ == "modifier_tache":
            compte = _modifier_tache(conn, a, jour)
            comptes.append(compte)
            change = change or compte.startswith("✓")
            continue
        if not titre:
            continue
        if type_ == "rdv":
            debut = _heure(a.get("heure_debut"))
            fin = _heure(a.get("heure_fin")) if debut else None
            if debut and (not fin or fin <= debut):
                fin = _plus(debut, 60)  # durée inconnue : une heure
            deja = conn.execute(
                "SELECT 1 FROM rendez_vous WHERE date = ? AND heure_debut IS ? AND lower(titre) = lower(?)",
                (d.isoformat(), debut, titre),
            ).fetchone()
            if not deja:
                conn.execute(
                    "INSERT INTO rendez_vous (titre, date, heure_debut, heure_fin, description) "
                    "VALUES (?, ?, ?, ?, 'Ajouté depuis la discussion avec Jarvis')",
                    (titre, d.isoformat(), debut, fin),
                )
                change = True
                horaire = f"{debut}–{fin}" if debut else "toute la journée"
                comptes.append(
                    f"✓ Rendez-vous ajouté : {titre}, {jour_en_clair(d, jour)} {horaire}."
                )
            if d >= jour and _a_un_plan(conn, d):
                a_replanifier.add(d)
        elif type_ == "tache":
            echeance = _date(a.get("date")) if a.get("date") else None
            deja = conn.execute(
                "SELECT id, date_echeance FROM taches WHERE statut IN ('todo', 'en_cours') "
                "AND lower(titre) = lower(?)",
                (titre,),
            ).fetchone()
            if deja and echeance and (deja[1] or "")[:10] != echeance.isoformat():
                # « fais-le pour demain » : Claude renvoie la même tâche avec la nouvelle date
                objectifs_repo.maj_echeance_tache(conn, deja[0], echeance.isoformat())
                change = True
                comptes.append(f"✓ Tâche déplacée : {titre}, pour {jour_en_clair(echeance, jour)}.")
            elif not deja:
                conn.execute(
                    "INSERT INTO taches (titre, description, priorite, date_echeance, statut) "
                    "VALUES (?, ?, 3, ?, 'todo')",
                    (titre, a.get("description"), echeance.isoformat() if echeance else None),
                )
                change = True
                quand = f", pour {jour_en_clair(echeance, jour)}" if echeance else ""
                comptes.append(f"✓ Tâche ajoutée : {titre}{quand}.")
    if relever:
        comptes += _relever(
            conn, maintenant, any(a.get("type") == "relever_comptes" for a in actions)
        )
    if a_replanifier:
        comptes += replanifier(conn, a_replanifier, jour, maintenant, evenements_du_jour)
        change = True
    if change:
        agenda_svc.signaler()  # rendez-vous et sessions partent dans l'agenda sans attendre
    return comptes


def replanifier(
    conn: sqlite3.Connection,
    jours: set[dt.date],
    jour: dt.date,
    maintenant: dt.datetime,
    evenements_du_jour: Callable[[dt.date], list[dict]],
) -> list[str]:
    """Refait le plan de chaque jour de `jours` ; une ligne de compte rendu par jour."""
    comptes = []
    for d in sorted(jours):
        conn.commit()  # le planificateur voit le rendez-vous ou le cours qu'on vient de changer
        creneaux = planificateur.planifier(conn, d, maintenant, evenements_du_jour(d))
        n = len(creneaux)
        nom = "d'aujourd'hui" if d == jour else f"de {jour_en_clair(d, jour)}"
        detail = f"{n} session{'s' if n > 1 else ''} de travail" if n else "rien à placer"
        comptes.append(f"✓ Plan {nom} refait : {detail}.")
    return comptes


def agenda_modifiable(conn: sqlite3.Connection, jour: dt.date) -> list[str]:
    """Rendez-vous et cours à venir, avec ce qu'il faut à Claude pour les modifier (#id, [jour
    heure]). Sert à la discussion et à la lecture des mails."""
    lignes = []
    rdv = conn.execute(
        "SELECT id, date, heure_debut, heure_fin, titre FROM rendez_vous WHERE date >= ? "
        "ORDER BY date, heure_debut LIMIT 30",
        (jour.isoformat(),),
    ).fetchall()
    if rdv:
        lignes.append("Rendez-vous à venir (#id pour les modifier) :")
        lignes += [
            f"- #{r[0]} {r[1]} {f'{r[2]}–{r[3]}' if r[2] else 'journée'} : {r[4]}" for r in rdv
        ]
    cours = []
    for i in range(JOURS_MODIFIABLES):
        d = jour + dt.timedelta(days=i)
        for c in emploi_du_temps.evenements_du_jour(d, conn):
            lieu = f", {c['lieu']}" if c["lieu"] else ""
            deplace = f" (déplacé, prévu le {c['origine']})" if c.get("modifie") else ""
            cours.append(f"- [{c['debut'][:10]} {c['debut'][11:]}] {c['titre']} jusqu'à "
                         f"{c['fin'][11:]}{lieu}{deplace}")  # fmt: skip
        for m in emploi_du_temps.annulees(conn, d):
            cours.append(f"- [{m['date_origine']} {m['debut_origine']}] {m['titre']} : ANNULÉ")
    if cours:
        lignes.append(
            f"Emploi du temps des {JOURS_MODIFIABLES} prochains jours "
            "([jour heure] pour modifier un cours) :"
        )
        lignes += cours
    return lignes


def _mesure(conn: sqlite3.Connection, a: dict, d: dt.date, jour: dt.date) -> str | None:
    """Écrit une valeur du journal ; compte rendu, ou None si la valeur est illisible."""
    champ = a.get("champ")
    if champ not in ia.CHAMPS_MESURE:
        return None
    valeur = ia.valeur_mesure(champ, a.get("valeur"))
    if valeur is None:
        return None
    ligne = journal_repo.lire(conn, d.isoformat()) or {}
    if ligne.get(champ) == valeur:
        return None  # déjà écrite (Claude voit les derniers échanges et peut la renvoyer)
    journal_repo.ecrire_colonne(conn, d.isoformat(), champ, valeur)
    note_svc._apres_heure(conn, d.isoformat(), champ)
    avant = f" (avant : {ligne[champ]})" if ligne.get(champ) is not None else ""
    titre = ia.titre_mesure(champ, valeur)
    return f"✓ Journal de {jour_en_clair(d, jour)} : {titre}{avant}."


def _regrouper(conn: sqlite3.Connection, sujet: str, matiere: str) -> str:
    if not (sujet or matiere).strip():
        return "✗ Pochette : je ne sais pas quelle matière regrouper."
    p = pochettes.regrouper(conn, sujet, matiere)
    if not (p["fichiers"] or p["notes"] or p["taches"]):
        return f"✗ Pochette « {p['titre']} » : rien trouvé dans tes cours, tes notes ni tes tâches."
    morceaux = [
        f"{n} {nom}{'s' if n > 1 else ''}"
        for n, nom in ((p["fichiers"], "fichier"), (p["notes"], "note"), (p["taches"], "échéance"))
        if n
    ]
    return f"✓ Pochette « {p['titre']} » : {', '.join(morceaux)}, dans Base de connaissance › Pochettes."


def _centimes(valeur: str) -> int | None:
    """« 300 », « 1 200,50 € », « 300 euros » → centimes entiers, sans float ; None si illisible."""
    v = re.sub(r"\s|€|euros?$", "", valeur.strip().lower()).replace(",", ".")
    m = re.fullmatch(r"(\d{1,9})(?:\.(\d{1,2}))?", v)
    return int(m[1]) * 100 + int((m[2] or "").ljust(2, "0")) if m else None


def _projet_financier(conn: sqlite3.Connection, a: dict, titre: str, jour: dt.date) -> str | None:
    """Crée ou complète un projet d'épargne (valeur = montant en euros, champ = descriptif) ;
    compte rendu, « ✗ » si rien n'a pu être fait, None s'il est déjà tel quel."""
    ref, montant, date = (str(a.get(c) or "").strip() for c in ("id", "valeur", "date"))
    description = str(a.get("champ") or "").strip()
    champs: dict = {"nom": titre} if titre else {}
    try:
        if montant:
            if (centimes := _centimes(montant)) is None:
                raise BudgetInvalide(f"montant illisible ({montant[:30]}).")
            champs["cible_centimes"] = centimes
        if date:
            if (d := _date(date)) is None:
                raise BudgetInvalide(f"date illisible ({date[:30]}).")
            champs["date_cible"] = d.isoformat()
        if description:
            champs["description"] = description[: epargne.DESCRIPTION_MAX]
        ref = ref.lstrip("#")
        if ref and not ref.isdecimal():
            raise BudgetInvalide("projet à modifier introuvable.")
        p, fait = epargne.noter_projet(conn, int(ref) if ref else None, champs, jour)
    except BudgetInvalide as exc:
        return f"✗ Projet financier{f' « {titre} »' if titre else ''} : {exc} Rien n'a changé."
    if fait is None:
        return None  # déjà noté (Claude voit les derniers échanges et peut le renvoyer)
    quand = ""
    if p["date_cible"]:
        d = dt.date.fromisoformat(p["date_cible"])
        quand = f", pour {jour_en_clair(d, jour)}{f' {d.year}' if d.year != jour.year else ''}"
    detail = f" ({p['description']})" if p["description"] else ""
    montant = plan_epargne.eur(p["cible_centimes"])
    return f"✓ Projet financier {fait} : {p['nom']}, {montant}{quand}{detail}. Page Finances."


def _montants(message: str) -> set[int]:
    """Montants écrits dans un message, en centimes (« 1 200,50 » compris)."""
    colle = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", message)
    nombres = re.findall(r"\d+(?:[.,]\d{1,2})?", f"{message} {colle}")
    return {c for n in nombres if (c := _centimes(n)) is not None}


def _livret(conn: sqlite3.Connection, a: dict, titre: str, message: str, jour: dt.date) -> str:
    """Change le solde d'un livret (champ = ajout, retrait ou solde, valeur = euros). Un ajout
    refait compterait double : le montant doit être dans le message auquel Jarvis répond, pas
    seulement dans un échange d'avant que Claude relit."""
    operation = str(a.get("champ") or "").strip()
    try:
        if operation not in ("ajout", "retrait", "solde") or not titre:
            raise BudgetInvalide("je n'ai pas compris quel livret, ou quoi en faire.")
        montant = _centimes(str(a.get("valeur") or ""))
        if montant is None:
            raise BudgetInvalide("montant illisible.")
        if montant not in _montants(message):
            raise BudgetInvalide("redis-moi le montant, en chiffres.")
        nom, avant, apres = epargne.bouger_livret(conn, titre, operation, montant, jour)
    except BudgetInvalide as exc:
        return f"✗ Livret{f' « {titre} »' if titre else ''} : {exc} Rien n'a changé."
    ancien = f" (avant : {plan_epargne.eur(avant)})" if avant is not None else ""
    return f"✓ {nom} : {plan_epargne.eur(apres)}{ancien}. Page Finances."


def _relever(conn: sqlite3.Connection, maintenant: dt.datetime, demandee: bool) -> list[str]:
    """Relit les comptes reliés à la banque ; sans banque reliée, ne le dit que si c'est demandé."""
    etat = banque.relever_bientot(conn, maintenant)
    if etat == "lancee":
        return [
            "✓ Je relis tes comptes à la banque : soldes à jour sur la page Finances dans une "
            "minute. Un virement tout récent peut n'y apparaître que demain."
        ]
    if etat == "recente":
        return ["✓ Tes comptes viennent d'être relus à la banque, il y a moins d'un quart d'heure."]
    return (
        ["✗ Comptes : aucune banque reliée. Ça se fait sur la page Finances."] if demandee else []
    )


def _suivi(
    conn: sqlite3.Connection, a: dict, type_: str, titre: str, d: dt.date, jour: dt.date
) -> str | None:
    """Crée, remplit ou arrête un suivi libre ; None s'il n'y avait rien à faire."""
    valeur = str(a.get("valeur") or "").strip()
    ref = str(a.get("id") or "").strip().lstrip("#")
    try:
        if type_ == "creer_suivi":
            s, fait = suivis.creer(conn, titre, str(a.get("champ") or "nombre"), valeur, jour)
            if fait is None:
                return None  # déjà en cours (Claude voit les derniers échanges et peut le renvoyer)
            return f"✓ Suivi {fait} : {s['nom']} ({suivis.GENRES[s['genre']]}). Page Journal."
        s = suivis.trouver(conn, int(ref) if re.fullmatch(r"\d{1,9}", ref) else None, titre)
        if type_ == "arreter_suivi":
            suivis.arreter(conn, s["id"])
            return f"✓ Suivi arrêté : {s['nom']}. Ses valeurs sont gardées."
        if not valeur:
            raise suivis.SuiviInvalide(f"{s['nom']} : valeur manquante.")
        clair, change = suivis.noter(conn, s["id"], d, valeur)
        if not change:
            return None  # déjà notée
        return f"✓ {s['nom']}, {jour_en_clair(d, jour)} : {clair}."
    except suivis.SuiviInvalide as exc:
        return f"✗ Suivi{f' « {titre} »' if titre else ''} : {exc} Rien n'a changé."


def _regle(conn: sqlite3.Connection, cle: str, valeur: str) -> str | None:
    """Change une règle réglable ; None si elle avait déjà cette valeur."""
    try:
        nouvelle, change = regles.regler(conn, cle, valeur)
    except regles.ReglageInvalide as exc:
        return f"✗ Règle : {exc} Rien n'a changé."
    clair = regles.en_clair(cle, nouvelle)
    return f"✓ Règle changée : {clair[0].lower()}{clair[1:]}." if change else None


def _regle_proposee(conn: sqlite3.Connection, a: dict) -> str:
    valeur = str(a.get("valeur") or "").strip()
    try:
        if valeur not in ("accepter", "refuser"):
            raise habitudes.PropositionIntrouvable("je ne sais pas quoi en faire.")
        clair = habitudes.decider(conn, _id(a) or 0, valeur == "accepter")
    except regles.ReglageInvalide as exc:
        return f"✗ Règle proposée : {exc} Rien n'a changé."
    return f"✓ Règle {'acceptée' if valeur == 'accepter' else 'refusée'} : {clair}."


def _revision(
    conn: sqlite3.Connection, uv: str, d: dt.date, valeur: str, jour: dt.date
) -> str | None:
    """Temps révisé un jour pour une UV ; None s'il est déjà noté."""
    try:
        minutes, _ = suivis.lire_valeur({"genre": "duree", "nom": uv, "unite": None}, valeur)
        if minutes is None:
            raise revisions.RevisionInvalide("durée manquante.")
        if not revisions.noter(conn, uv, d, int(minutes), jour):
            return None
    except (revisions.RevisionInvalide, suivis.SuiviInvalide) as exc:
        return f"✗ Révision{f' « {uv} »' if uv else ''} : {exc} Rien n'a changé."
    quand = jour_en_clair(d, jour)
    if not minutes:
        return f"✓ Révision effacée : {uv.upper()}, {quand}."
    return f"✓ Révision notée : {uv.upper()}, {quand}, {revisions.duree(minutes / 60)}."


def _id(a: dict) -> int | None:
    ref = str(a.get("id") or "").strip().lstrip("#")
    return int(ref) if re.fullmatch(r"\d{1,9}", ref) else None


def _routine(
    conn: sqlite3.Connection, a: dict, type_: str, titre: str, maintenant: dt.datetime
) -> str | None:
    """Crée ou change une routine (champ = jours, valeur = condition, `etapes`), ou la met en
    pause, la relance, la supprime (valeur) ; None s'il n'y avait rien à changer."""
    valeur = str(a.get("valeur") or "").strip()
    try:
        if type_ == "gerer_routine":
            ref = _id(a) or 0
            if valeur == "supprimer":
                return f"✓ Routine supprimée : {routines.supprimer(conn, ref)['nom']}."
            if valeur not in ("pause", "reprendre"):
                raise routines.RoutineInvalide("je ne sais pas quoi en faire.")
            r = routines.activer(conn, ref, valeur == "reprendre", maintenant)
            return f"✓ Routine {'relancée' if valeur == 'reprendre' else 'en pause'} : {r['nom']}."
        champs = {
            "nom": titre,
            "heure": str(a.get("heure_debut") or ""),
            "jours": str(a.get("champ") or ""),
            "condition": valeur,
            "etapes": a.get("etapes"),
        }
        if a.get("id") and _id(a) is None:
            raise routines.RoutineIntrouvable("Routine introuvable.")
        r, fait = routines.enregistrer(conn, champs, maintenant, _id(a))
        if fait is None:
            return None  # déjà enregistrée telle quelle
        clair = routines.en_clair(r)
        return f"✓ Routine {fait} : {r['nom']}, {clair['quand']} : {' ; '.join(clair['etapes'])}."
    except routines.RoutineInvalide as exc:
        return f"✗ Routine{f' « {titre} »' if titre else ''} : {exc} Rien n'a changé."


def _nom(m: dict) -> str:
    return (m.get("titre") or m["texte"]).rstrip(".") + "."


def _apprentissage(
    conn: sqlite3.Connection, a: dict, type_: str, titre: str, jour: dt.date
) -> str | None:
    valeur = str(a.get("valeur") or "").strip()
    try:
        if type_ == "demande_evolution":
            d = apprentissage.demander(conn, titre, str(a.get("champ") or ""), valeur, jour)
            if d is None:
                return None  # déjà notée
            return f"✓ Demande notée pour Claude Code : {d['titre']}. Page Automatisations."
        if type_ == "noter_fait":
            return f"✓ Je retiens : {apprentissage.retenir(conn, titre, jour)['texte']}"
        ref = _id(a) or 0
        table, nom, e = (
            ("faits", "Fait", "") if type_ == "gerer_fait" else ("methodes", "Méthode", "e")
        )
        if valeur == "accepter":
            m = apprentissage.accepter(conn, ref, table)
            return f"✓ {nom} retenu{e} : {_nom(m)}"
        if valeur == "refuser":
            m = apprentissage.refuser(conn, ref, table)
            return f"✓ {nom} refusé{e} : {_nom(m)}"
        if valeur == "oublier":
            m = apprentissage.oublier(conn, table, ref)
            return f"✓ {nom} oublié{e} : {_nom(m)}"
        raise apprentissage.ApprentissageInvalide("je ne sais pas quoi en faire.")
    except apprentissage.ApprentissageInvalide as exc:
        return f"✗ {titre or 'Méthode'} : {exc} Rien n'a changé."


def _a_un_plan(conn: sqlite3.Connection, d: dt.date) -> bool:
    return bool(
        conn.execute(
            "SELECT 1 FROM plan_creneaux WHERE date = ? AND statut = 'prevu'", (d.isoformat(),)
        ).fetchone()
    )


def _minutes(heure: str) -> int:
    return int(heure[:2]) * 60 + int(heure[3:])


def _modifier_rdv(conn: sqlite3.Connection, a: dict, jour: dt.date) -> tuple[str, set[dt.date]]:
    """Déplace ou supprime un rendez-vous ; (compte rendu, jours dont le plan change)."""
    try:
        rdv = conn.execute(
            "SELECT * FROM rendez_vous WHERE id = ?", (int(str(a.get("id") or "").lstrip("#")),)
        ).fetchone()
    except ValueError:
        rdv = None
    if rdv is None:
        return "✗ Rendez-vous à modifier introuvable : rien n'a changé.", set()
    titre, avant = rdv["titre"], dt.date.fromisoformat(rdv["date"])
    if str(a.get("valeur") or "").strip() == "annule":
        conn.execute("DELETE FROM rendez_vous WHERE id = ?", (rdv["id"],))
        return f"✓ Rendez-vous supprimé : {titre}, {jour_en_clair(avant, jour)}.", {avant}
    d = _date(a.get("date")) or avant
    debut = _heure(a.get("heure_debut")) or rdv["heure_debut"]
    fin = _heure(a.get("heure_fin"))
    if debut and not fin:  # même durée qu'avant, une heure si elle était inconnue
        duree = 60
        if rdv["heure_debut"] and rdv["heure_fin"]:
            duree = _minutes(rdv["heure_fin"]) - _minutes(rdv["heure_debut"])
        fin = _plus(debut, max(duree, 15))
    if debut and fin and fin <= debut:
        fin = _plus(debut, 60)
    if (d.isoformat(), debut, fin if debut else None) == (
        rdv["date"],
        rdv["heure_debut"],
        rdv["heure_fin"] if rdv["heure_debut"] else None,
    ):
        return f"✗ Rendez-vous « {titre} » : rien à changer, il est déjà à cet horaire.", set()
    conn.execute(
        "UPDATE rendez_vous SET date = ?, heure_debut = ?, heure_fin = ? WHERE id = ?",
        (d.isoformat(), debut, fin if debut else None, rdv["id"]),
    )
    horaire = f"{debut}–{fin}" if debut else "toute la journée"
    return f"✓ Rendez-vous déplacé : {titre}, {jour_en_clair(d, jour)} {horaire}.", {avant, d}


def _modifier_cours(conn: sqlite3.Connection, a: dict, jour: dt.date) -> tuple[str, set[dt.date]]:
    """Annule, déplace, change de salle ou rétablit une séance de l'emploi du temps, trouvée par
    son jour et son heure (`id` = « AAAA-MM-JJ HH:MM », comme montré à Claude)."""
    ref = str(a.get("id") or "").strip("[] ")
    d_ref, h_ref = _date(ref[:10]), _heure(ref[11:16])
    valeur = str(a.get("valeur") or "").strip()
    if d_ref and h_ref and valeur == "retablir":
        m = emploi_du_temps.retablir_a(conn, d_ref, h_ref)
        if m is None:
            return "✗ Cours à rétablir introuvable : rien n'a changé.", set()
        d = dt.date.fromisoformat(m["date_origine"])
        compte = f"✓ Cours rétabli : {m['titre']}, {jour_en_clair(d, jour)} {m['debut_origine']}."
        return compte, {d_ref, d}
    cours = emploi_du_temps.trouver(conn, d_ref, h_ref) if d_ref and h_ref else None
    if cours is None:
        return "✗ Cours à modifier introuvable dans l'emploi du temps : rien n'a changé.", set()
    titre, avant = cours["titre"], {d_ref, _date(cours["origine"])}
    if valeur == "annule":
        emploi_du_temps.modifier(conn, cours, annule=True, source=a.get("source") or "discussion")
        return f"✓ Cours annulé : {titre}, {jour_en_clair(d_ref, jour)} {h_ref}.", avant
    d = _date(a.get("date")) or d_ref
    debut = _heure(a.get("heure_debut")) or h_ref
    fin = _heure(a.get("heure_fin"))
    if not fin or fin <= debut:  # même durée qu'avant
        duree = _minutes(cours["fin"][11:16]) - _minutes(h_ref)
        fin = _plus(debut, max(duree, 15))
    lieu = " ".join(str(a.get("champ") or "").split())[:100] or cours["lieu"]
    if (d, debut, fin, lieu) == (d_ref, h_ref, cours["fin"][11:16], cours["lieu"]):
        return f"✗ Cours « {titre} » : rien à changer, il est déjà à cet horaire.", set()
    emploi_du_temps.modifier(
        conn, cours, date=d, debut=debut, fin=fin, lieu=lieu, source=a.get("source") or "discussion"
    )
    salle = f", salle {lieu}" if lieu and lieu != cours["lieu"] else ""
    quoi = "changé de salle" if (d, debut) == (d_ref, h_ref) else "déplacé"
    return f"✓ Cours {quoi} : {titre}, {jour_en_clair(d, jour)} {debut}–{fin}{salle}.", avant | {d}


def _modifier_tache(conn: sqlite3.Connection, a: dict, jour: dt.date) -> str:
    """Change l'échéance d'une tâche ouverte, la coche ou l'annule ; compte rendu, « ✗ » si rien
    n'a pu être fait (Tim doit le savoir : Claude a déjà dit qu'il le faisait)."""
    try:
        tache = objectifs_repo.tache(conn, int(str(a.get("id") or "").lstrip("#")))
    except ValueError:
        tache = None
    if tache is None or tache["statut"] not in ("todo", "en_cours"):
        return "✗ Tâche à modifier introuvable : rien n'a changé."
    titre, valeur = tache["titre"], str(a.get("valeur") or "").strip()
    if valeur == "fait":
        objectifs_repo.maj_statut_tache(conn, tache["id"], True)
        return f"✓ Tâche cochée : {titre}."
    if valeur == "annule":
        objectifs_repo.annuler_tache(conn, tache["id"])
        return f"✓ Tâche supprimée : {titre}."
    if valeur == "sans_date":
        objectifs_repo.maj_echeance_tache(conn, tache["id"], None)
        return f"✓ Tâche sans échéance : {titre}."
    echeance = _date(a.get("date"))
    if echeance is None:
        return f"✗ Nouvelle date illisible pour « {titre} » : rien n'a changé."
    objectifs_repo.maj_echeance_tache(conn, tache["id"], echeance.isoformat())
    return f"✓ Tâche déplacée : {titre}, pour {jour_en_clair(echeance, jour)}."


def _valider_note(conn: sqlite3.Connection, d: dt.date, jour: dt.date) -> str | None:
    """Valide les propositions en attente de la note du jour `d` ; compte rendu."""
    ids = [
        r[0]
        for r in conn.execute(
            "SELECT p.id FROM propositions p JOIN note_blocs b ON b.id = p.bloc_id "
            "WHERE b.date_note = ? AND p.statut = 'proposee' ORDER BY p.id",
            (d.isoformat(),),
        )
    ]
    if not ids:
        return f"Rien à valider dans la note de {jour_en_clair(d, jour)}."
    faites = 0
    for pid in ids:
        try:
            note_svc.valider(conn, pid)
            faites += 1
        except (note_svc.NoteInvalide, note_svc.ActionImpossible):
            pass  # « À qualifier », date ou valeur manquante : à retoucher sur la page Note
    reste = len(ids) - faites
    detail = f", {reste} à retoucher sur la page Note" if reste else ""
    return f"✓ Note de {jour_en_clair(d, jour)} : {faites} proposition(s) validée(s){detail}."


def fichier_du_jour(jour: dt.date) -> Path:
    return resume.dossier_obsidian() / "Discussions" / f"{jour.isoformat()}.md"


def noter(
    moment: dt.datetime, question: str, reponse: str, sources: list[str] | None = None
) -> Path | None:
    """Ajoute l'échange au fichier Markdown du jour (créé avec son en-tête). None si l'écriture
    échoue : l'historique ne doit jamais bloquer la discussion."""
    chemin = fichier_du_jour(moment.date())
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        nouveau = not chemin.exists()
        with chemin.open("a", encoding="utf-8") as f:
            if nouveau:
                f.write(
                    "---\n"
                    f"date: {moment.date().isoformat()}\n"
                    "type: discussion-jarvis\n"
                    "tags: [jarvis, discussion]\n"
                    "---\n\n"
                    f"# Discussion avec Jarvis, {jour_en_clair(moment.date(), dt.date.min)}"
                    f" {moment.year}\n"
                )
            citation = "\n".join(
                f"> {ligne}" if ligne else ">" for ligne in reponse.strip().splitlines()
            )
            f.write(
                f"\n## {moment:%H:%M}\n\n**Moi** : {question.strip()}\n\n**Jarvis** :\n{citation}\n"
            )
            if sources:
                f.write(f"\n*Sources : {' · '.join(sources)}*\n")
        return chemin
    except OSError:
        return None
