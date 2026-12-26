"""Résumé de la semaine écrit par Claude : ce qui a été fait, décidé, appris, et ce qui a glissé.

Matière (lundi → dimanche) : la note du jour, les décisions, idées et choses apprises validées,
les tâches faites et celles dont l'échéance est passée sans être faites, le journal (travail,
notions, concentration, sommeil, poids) et les séances de sport. Claude n'écrit qu'à partir de ces
faits (consigne `CONSIGNE`), en Markdown, sections fixes.

- Écrit tout seul le dimanche à partir de 20 h (rattrapé le lundi si le PC était éteint), par la
  boucle `demarrer` (lanceur seulement, `JARVIS_QUOTIDIEN=1`) ; réécrit à la demande (page Bilan).
- Gardé dans `resumes_semaine`, et copié dans Obsidian : `<dossier>/Résumés/AAAA-Sxx.md`, où
  `<dossier>` vient de `JARVIS_OBSIDIAN` (secrets.env ou environnement), par défaut
  `~/Obsidian-prep/Jarvis` en attendant le coffre sur ce PC.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import sqlite3
import threading
from pathlib import Path

from src.cerveau import ia
from src.config import get_secret
from src.core import methode
from src.core.tz import now_local
from src.database.connection import db_session
from src.services import suivis, tendances

log = logging.getLogger(__name__)

MODELE = "sonnet"  # une fois par semaine : la qualité d'écriture compte plus que la vitesse
DELAI_S = 240
HEURE_AUTO = 20  # le dimanche, à partir de 20 h
_MAX_NOTE = 6000  # caractères de note par jour envoyés au plus

CONSIGNE = """Tu écris le résumé hebdomadaire de Tim (%PROFIL%). On te donne les faits bruts de sa
semaine. Écris en français, en Markdown, à la deuxième personne (« tu »), ton direct et
bienveillant, sans flatterie. N'invente rien : chaque phrase s'appuie sur les faits fournis ; si
une section n'a pas de matière, écris « Rien de noté. ».
S'il y a un bloc <methode> (sa Boussole, son Unfair Advantage, son PAO), juge la semaine face à
eux : cibles du mode P.A.C.E., limites rouges, livrables qui approchent, chantier du semestre.

Sections, dans cet ordre, chacune en `## Titre` suivie de puces courtes (5 au plus) :
## En bref — 2 ou 3 phrases : le fil de la semaine, en prose, pas en puces.
## Fait — ce qui a avancé (tâches faites, travail rédigé, projets).
## Décidé — les décisions prises.
## Appris — notions et choses apprises.
## Corps — sport, sommeil (moyenne si possible), poids.
## Ce qui a glissé — tâches en retard ou repoussées, champs du journal souvent vides.
## Semaine prochaine — 3 priorités concrètes tirées des faits (échéances qui arrivent, retards,
tendances et correction calculées par Jarvis).

Dates : « lundi », « mardi 9 »… jamais au format ISO."""

SCHEMA = {
    "type": "object",
    "properties": {"texte": {"type": "string"}},
    "required": ["texte"],
    "additionalProperties": False,
}


def lundi_de(jour: dt.date) -> dt.date:
    return jour - dt.timedelta(days=jour.weekday())


def etiquette(lundi: dt.date) -> str:
    annee, semaine, _ = lundi.isocalendar()
    return f"{annee}-S{semaine:02d}"


def matiere(conn: sqlite3.Connection, lundi: dt.date) -> str:
    """Les faits de la semaine, en texte, pour Claude. Vide s'il n'y a rien du tout."""
    a, b = lundi.isoformat(), (lundi + dt.timedelta(days=6)).isoformat()
    # « en retard » : échéance passée à la fin de la semaine, ou dès aujourd'hui pour la semaine en cours
    limite = min(lundi + dt.timedelta(days=7), now_local().date()).isoformat()
    p = {"a": a, "b": b, "fin": f"{b} 23:59:59", "limite": limite}
    parties: list[str] = []

    def section(titre: str, lignes: list[str]) -> None:
        if lignes:
            parties.append(f"### {titre}\n" + "\n".join(lignes))

    notes: dict[str, list[str]] = {}
    for r in conn.execute(
        "SELECT date_note, texte FROM notes_jour WHERE date_note BETWEEN :a AND :b ORDER BY id", p
    ):
        notes.setdefault(r[0], []).append(r[1].strip())
    section(
        "Note du jour (texte brut)",
        [f"[{d}]\n{chr(10).join(t)[:_MAX_NOTE]}" for d, t in sorted(notes.items())],
    )
    for type_, titre in (("decision", "Décisions"), ("appris", "Appris"), ("idee", "Idées")):
        section(
            titre,
            [
                f"- [{r[0]}] {r[1]}"
                for r in conn.execute(
                    "SELECT b.date_note, p.titre FROM propositions p JOIN note_blocs b ON b.id = p.bloc_id "
                    "WHERE p.type = :t AND p.statut = 'validee' AND b.date_note BETWEEN :a AND :b "
                    "ORDER BY b.date_note, p.id",
                    {**p, "t": type_},
                )
            ],
        )
    section(
        "Tâches faites",
        [
            f"- [{r[0][:10]}] {r[1]}"
            for r in conn.execute(
                "SELECT completed_at, titre FROM taches WHERE statut = 'fait' "
                "AND completed_at BETWEEN :a AND :fin ORDER BY completed_at",
                p,
            )
        ],
    )
    section(
        "Tâches en retard (échéance passée, pas faites)",
        [
            f"- échéance {r[0][:10]} : {r[1]}"
            for r in conn.execute(
                "SELECT date_echeance, titre FROM taches WHERE statut IN ('todo', 'en_cours') "
                "AND substr(date_echeance, 1, 10) < :limite ORDER BY date_echeance",
                p,
            )
        ],
    )
    section(
        "Échéances de la semaine suivante",
        [
            f"- {r[0][:10]} : {r[1]}{' (' + r[2] + ')' if r[2] else ''}"
            for r in conn.execute(
                "SELECT date_echeance, titre, genre FROM taches WHERE statut IN ('todo', 'en_cours') "
                "AND substr(date_echeance, 1, 10) > :b "
                "AND substr(date_echeance, 1, 10) <= date(:b, '+7 day') ORDER BY date_echeance",
                p,
            )
        ],
    )
    champs = (
        ("travail_redige", "travail"),
        ("notions", "notions"),
        ("focus_min", "concentration (min)"),
        ("nlh_avancement", "NLH"),
        ("sommeil_min", "sommeil (min)"),
        ("poids_kg", "poids (kg)"),
    )
    journal = []
    for r in conn.execute(
        "SELECT * FROM journal_quotidien WHERE date_entry BETWEEN :a AND :b ORDER BY date_entry", p
    ):
        r = dict(r)
        faits = [f"{nom} : {r[c]}" for c, nom in champs if r.get(c) not in (None, "")]
        vides = [nom for c, nom in champs[:3] if r.get(c) in (None, "")]
        journal.append(
            f"- [{r['date_entry']}] "
            + (" ; ".join(faits) or "rien")
            + (f" (vides : {', '.join(vides)})" if vides else "")
        )
    section("Journal", journal)
    section(
        "Séances de sport",
        [
            f"- [{r[0]}] {r[1]}{f' {r[2]} min' if r[2] else ''}{f' : {r[3]}' if r[3] else ''}"
            for r in conn.execute(
                "SELECT date_entry, categorie, duree_min, notes FROM journal_seances "
                "WHERE date_entry BETWEEN :a AND :b ORDER BY date_entry, id",
                p,
            )
        ],
    )
    section("Suivis libres", [f"- [{d}] {t}" for d, t in suivis.par_jour(conn, a, b).items()])
    if not parties:
        return ""
    dernier = min(lundi + dt.timedelta(days=6), now_local().date())
    section("Cibles et tendances (calculées par Jarvis)", tendances.en_texte(conn, dernier)[1:])
    return f"Semaine du lundi {a} au dimanche {b}.\n\n" + "\n\n".join(parties)


def lire(conn: sqlite3.Connection, lundi: dt.date) -> dict | None:
    r = conn.execute(
        "SELECT lundi, texte, cree_le FROM resumes_semaine WHERE lundi = ?", (lundi.isoformat(),)
    ).fetchone()
    return dict(r) if r else None


def semaines(conn: sqlite3.Connection) -> list[str]:
    """Lundis des semaines qui ont un résumé, la plus récente d'abord."""
    return [r[0] for r in conn.execute("SELECT lundi FROM resumes_semaine ORDER BY lundi DESC")]


def dossier_obsidian() -> Path:
    return Path(
        get_secret("jarvis", "obsidian", "") or Path.home() / "Obsidian-prep" / "Jarvis"
    ).expanduser()


def exporter(lundi: dt.date, texte: str) -> Path:
    """Copie le résumé dans Obsidian (écrase la version précédente de la même semaine)."""
    dossier = dossier_obsidian() / "Résumés"
    dossier.mkdir(parents=True, exist_ok=True)
    dimanche = lundi + dt.timedelta(days=6)
    chemin = dossier / f"{etiquette(lundi)}.md"
    chemin.write_text(
        "---\n"
        f"semaine: {etiquette(lundi)}\n"
        f"du: {lundi.isoformat()}\n"
        f"au: {dimanche.isoformat()}\n"
        "type: resume-hebdo\n"
        "tags: [jarvis, resume]\n"
        "---\n\n"
        f"# Semaine {etiquette(lundi)}\n\n{texte.strip()}\n",
        encoding="utf-8",
    )
    return chemin


class RienAResumer(Exception):
    """Aucune donnée cette semaine-là."""


def ecrire(lundi: dt.date) -> dict:
    """Fait écrire (ou réécrire) le résumé de la semaine par Claude, le garde et l'exporte.
    RienAResumer si la semaine est vide, ia.IAIndisponible si Claude ne répond pas."""
    with db_session() as conn:
        faits = matiere(conn, lundi)
    if not faits:
        raise RienAResumer("Rien de noté cette semaine-là : pas de résumé à écrire.")
    if methode_txt := methode.pour_claude():  # juger la semaine face à ses objectifs
        faits = f"{methode_txt}\n\n{faits}"
    sortie = ia.appeler(faits, CONSIGNE, SCHEMA, modele=MODELE, delai=DELAI_S)
    texte = str(sortie.get("texte") or "").strip()
    if not texte:
        raise ia.IAIndisponible("Claude a renvoyé un résumé vide.")
    with db_session() as conn:
        conn.execute(
            "INSERT INTO resumes_semaine (lundi, texte) VALUES (?, ?) "
            "ON CONFLICT (lundi) DO UPDATE SET texte = excluded.texte, "
            "cree_le = datetime('now', 'localtime')",
            (lundi.isoformat(), texte),
        )
        resume = lire(conn, lundi)
    try:
        exporter(lundi, texte)
    except (
        OSError
    ) as exc:  # dossier Obsidian absent ou en lecture seule : le résumé reste dans Jarvis
        log.warning("Résumé : copie dans Obsidian impossible (%s)", exc)
    return resume


def a_ecrire(conn: sqlite3.Connection, maintenant: dt.datetime) -> dt.date | None:
    """Semaine à résumer automatiquement maintenant, ou None : la semaine en cours le dimanche dès
    HEURE_AUTO, sinon la semaine passée si elle n'a pas de résumé (PC éteint le dimanche soir)."""
    jour = maintenant.date()
    if jour.weekday() == 6 and maintenant.hour >= HEURE_AUTO:
        lundi = lundi_de(jour)
    else:
        lundi = lundi_de(jour) - dt.timedelta(days=7)
    return None if lire(conn, lundi) else lundi


_arret = threading.Event()


def demarrer(intervalle: float = 1800) -> bool:
    """Toutes les 30 min, écrit le résumé dû (voir `a_ecrire`). Lanceur seulement."""
    if os.environ.get("JARVIS_QUOTIDIEN") != "1":
        return False
    _arret.clear()

    def boucle() -> None:
        essais: dict[dt.date, int] = {}  # semaine vide : 1 essai ; Claude en échec : 3 essais
        while not _arret.is_set():
            try:
                with db_session() as conn:
                    lundi = a_ecrire(conn, now_local())
                if lundi and essais.get(lundi, 0) < 3:
                    essais[lundi] = essais.get(lundi, 0) + 1
                    ecrire(lundi)
                    log.info("Résumé de la semaine %s écrit", etiquette(lundi))
            except RienAResumer:
                essais[lundi] = 3
            except Exception as exc:  # Claude absent, base occupée : nouvel essai dans 30 min
                log.warning("Résumé de la semaine : échec (%s)", exc)
            _arret.wait(intervalle)

    threading.Thread(target=boucle, name="resume", daemon=True).start()
    return True


def arreter() -> None:
    _arret.set()
