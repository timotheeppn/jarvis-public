"""Discussion avec Jarvis : actions demandées dans le chat, et historique des échanges.

Actions : Claude (src/cerveau/question.py) renvoie, en plus de sa réponse, ce que Tim lui demande
de faire (« j'ai un rdv médical à 16 h, mets à jour le planning ») :
- `rdv` → table `rendez_vous` (puis l'agenda, app Calendrier, à l'échange suivant) ;
- `tache` → table `taches` (page Objectifs) ;
- `replanifier` → le planificateur refait le plan de ce jour-là ;
- `mesure` → une valeur du journal (lever, coucher, poids, sommeil, écran) du jour donné ; un
  lever ou un coucher recalcule le sommeil ;
- `valider_note` → valide les propositions en attente de la note de ce jour-là (celles qui ont
  besoin d'une retouche restent à faire à la main).
Un rendez-vous ajouté un jour qui a déjà un plan le fait refaire, sans qu'il faille le demander.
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

from src.cerveau import ia, resume
from src.cerveau import service as note_svc
from src.repositories import journal as journal_repo
from src.services import agenda as agenda_svc
from src.services import planificateur

TYPES = ("rdv", "tache", "replanifier", "mesure", "valider_note")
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
) -> list[str]:
    """Fait les actions valides et renvoie une ligne de compte rendu par action (« ✓ … »)."""
    comptes: list[str] = []
    a_replanifier: set[dt.date] = set()
    change = False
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
            a_ajuster = conn.execute(
                "SELECT 1 FROM plan_creneaux WHERE date = ? AND statut = 'prevu'", (d.isoformat(),)
            ).fetchone()
            if a_ajuster and d >= jour:
                a_replanifier.add(d)
        elif type_ == "tache":
            echeance = _date(a.get("date")) if a.get("date") else None
            deja = conn.execute(
                "SELECT 1 FROM taches WHERE statut IN ('todo', 'en_cours') AND lower(titre) = lower(?)",
                (titre,),
            ).fetchone()
            if not deja:
                conn.execute(
                    "INSERT INTO taches (titre, priorite, date_echeance, statut) VALUES (?, 3, ?, 'todo')",
                    (titre, echeance.isoformat() if echeance else None),
                )
                change = True
                quand = f", pour {jour_en_clair(echeance, jour)}" if echeance else ""
                comptes.append(f"✓ Tâche ajoutée : {titre}{quand}.")
    for d in sorted(a_replanifier):
        conn.commit()  # le planificateur voit le rendez-vous qu'on vient d'ajouter
        creneaux = planificateur.planifier(conn, d, maintenant, evenements_du_jour(d))
        n = len(creneaux)
        nom = "d'aujourd'hui" if d == jour else f"de {jour_en_clair(d, jour)}"
        detail = f"{n} session{'s' if n > 1 else ''} de travail" if n else "rien à placer"
        comptes.append(f"✓ Plan {nom} refait : {detail}.")
        change = True
    if change:
        agenda_svc.signaler()  # rendez-vous et sessions partent dans l'agenda sans attendre
    return comptes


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
