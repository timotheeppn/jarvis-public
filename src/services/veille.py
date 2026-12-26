"""Ce que Jarvis fait remarquer à Tim sans qu'il ouvre l'app : des notifications (Scriptable).

Règles simples, sans IA, passées toutes les 10 minutes par `journee.py` entre midi et 21 h :
- `silence` : rien noté depuis 3 jours ou plus, au plus une fois tous les 3 jours ;
- `sommeil` : sommeil pas saisi depuis 3 jours ou plus, au même rythme ;
- `analyse` (dimanche dès 17 h) : cibles tenues, tendances et une correction (`tendances.py`) ;
- `regle` : une règle proposée d'après ses habitudes attend sa réponse (`habitudes.py`) ;
- `semaine` (dès mercredi) : ce qui manque pour tenir les cibles de la semaine (révision, sport,
  Pilotest) si le rythme est trop bas, au plus un jour sur deux.
Quand rien n'est noté, `silence` part seule : le reste serait faux. Une nouvelle notification remplace
la précédente du même genre, qui passe en lue. Les tâches et le plan du jour n'y sont pas : Tim les
voit déjà dans Rappels et le Calendrier.

« Noté » veut dire saisi par Tim : journal, note, tâche cochée, chrono, séance, suivi, Pilotest. Ce qui
arrive tout seul (app Santé, temps d'écran, poids) ne compte pas. Le rappel de 21 h 45 (`soiree.py`)
change aussi de phrase après 2 jours de silence.
"""

from __future__ import annotations

import datetime as dt
import sqlite3

from src.cerveau import regles
from src.repositories import notifications as depot
from src.services import habitudes, tendances

HEURE_DEBUT, HEURE_FIN = 12, 21
HEURE_ANALYSE = 17  # le dimanche, avant la revue
SOMMEIL_SUIVI = 60  # au-delà, le sommeil n'est plus suivi : on n'en parle plus
ECART = {
    "silence": 3,
    "sommeil": 3,
    "semaine": 2,
    "analyse": 6,
    "regle": 7,
}  # jours entre deux rappels
PAGES = {
    "silence": "note",
    "sommeil": "journal",
    "semaine": "bilan",
    "analyse": "bilan",
    "regle": "bilan",
}
RYTHME = 0.75  # alerte si moins de 75 % de ce qui était attendu à cette date
MANQUE_MIN = {"revision": 60, "seances": 1, "pilotest": 1}

_SIGNES = """
SELECT max(j) FROM (
    SELECT max(date_entry) AS j FROM journal_quotidien
     WHERE coalesce(travail_redige, notions, nlh_avancement, coucher, lever, sommeil_min) IS NOT NULL
    UNION ALL SELECT max(date_note) FROM notes_jour
    UNION ALL SELECT max(date(completed_at, 'localtime')) FROM taches WHERE statut = 'fait'
    UNION ALL SELECT max(date_session) FROM focus_sessions
    UNION ALL SELECT max(date) FROM suivi_valeurs
    UNION ALL SELECT max(date) FROM pilotest_sessions
    UNION ALL SELECT max(date_entry) FROM journal_seances s WHERE NOT EXISTS (
        SELECT 1 FROM sante_journal x
         WHERE x.genre = 'seance' AND x.date_entry = s.date_entry AND x.categorie = s.categorie)
) WHERE j <= ?
"""


def _jours_depuis(date: str | None, jour: dt.date) -> int | None:
    return (jour - dt.date.fromisoformat(date[:10])).days if date else None


def jours_de_silence(conn: sqlite3.Connection, jour: dt.date) -> int | None:
    """Jours écoulés depuis la dernière saisie de Tim (0 : aujourd'hui) ; None s'il n'y en a aucune."""
    return _jours_depuis(conn.execute(_SIGNES, (jour.isoformat(),)).fetchone()[0], jour)


def jours_sans_sommeil(conn: sqlite3.Connection, jour: dt.date) -> int | None:
    r = conn.execute(
        "SELECT max(date_entry) FROM journal_quotidien "
        "WHERE sommeil_min IS NOT NULL AND date_entry <= ?",
        (jour.isoformat(),),
    ).fetchone()
    return _jours_depuis(r[0], jour)


def manques(bilan: dict[str, tuple[float, float]], jour: dt.date) -> dict[str, float]:
    """Ce qui manque pour chaque cible dont le rythme est trop bas à cette date."""
    part = jour.weekday() / 7  # jours finis depuis lundi
    return {
        c: cible - fait
        for c, (fait, cible) in bilan.items()
        if c in MANQUE_MIN and cible - fait >= MANQUE_MIN[c] and fait < cible * part * RYTHME
    }


def _en_clair(code: str, n: float) -> str:
    suite = {"revision": "de cours", "seances": "de sport", "pilotest": "Pilotest"}[code]
    return f"{tendances.en_clair(code, n)} {suite}"


def _liste(elements: list[str]) -> str:
    return " et ".join([", ".join(elements[:-1]), elements[-1]] if len(elements) > 1 else elements)


def message_semaine(bilan: dict[str, tuple[float, float]], jour: dt.date) -> tuple[str, str] | None:
    manque = manques(bilan, jour)
    if not manque:
        return None
    titre = f"Il te manque {_liste([_en_clair(c, n) for c, n in manque.items()])}"
    faits = [
        f"{tendances.en_clair(c, bilan[c][0])} sur {_en_clair(c, bilan[c][1])}" for c in manque
    ]
    fin = "ce soir" if jour.weekday() == 6 else "dimanche soir"
    return titre, f"Depuis lundi : {' ; '.join(faits)}. Pour tenir ta semaine, d'ici {fin}."


def a_dire(conn: sqlite3.Connection, maintenant: dt.datetime) -> dict[str, tuple[str, str]]:
    """{genre : (titre, texte)} de ce qui mérite une notification maintenant, sans tenir compte de
    ce qui a déjà été envoyé."""
    jour, messages = maintenant.date(), {}
    if not HEURE_DEBUT <= maintenant.hour < HEURE_FIN:
        return {}
    silence = jours_de_silence(conn, jour)
    if silence is not None and silence >= int(regles.reglage(conn, "silence_jours")):
        messages["silence"] = (
            f"Rien noté depuis {silence} jour{'s' if silence > 1 else ''}",
            "Raconte-moi en une phrase ce que tu as fait : je remplis le reste et j'adapte ton plan.",
        )
        return messages
    nuits = jours_sans_sommeil(conn, jour)
    if nuits and int(regles.reglage(conn, "sommeil_jours")) <= nuits <= SOMMEIL_SUIVI:
        messages["sommeil"] = (
            f"Sommeil pas noté depuis {nuits} jour{'s' if nuits > 1 else ''}",
            "Dis-moi à quelle heure tu t'es couché et levé, je calcule la durée.",
        )
    if jour.weekday() == 6 and maintenant.hour >= HEURE_ANALYSE:
        if m := tendances.message_du_dimanche(conn, jour):
            messages["analyse"] = m
    elif jour.weekday() >= 2 and (m := message_semaine(tendances.bilan_semaine(conn, jour), jour)):
        messages["semaine"] = m
    if proposees := habitudes.proposees(conn):
        p = proposees[0]
        messages["regle"] = (
            "Une règle à te proposer",
            f"{p['regle']} ? {p['raison']} Réponds dans le Bilan ou dans la discussion.",
        )
    return messages


def passer(conn: sqlite3.Connection, maintenant: dt.datetime) -> list[str]:
    """Envoie ce qui est à dire et ne l'a pas été récemment ; renvoie les genres envoyés."""
    envoyes = []
    for genre, (titre, texte) in a_dire(conn, maintenant).items():
        precedente = depot.derniere(conn, genre)
        depuis = _jours_depuis(precedente["cree_le"], maintenant.date()) if precedente else None
        if depuis is not None and depuis < ECART[genre]:
            continue
        depot.marquer_source_lue(conn, genre)
        depot.ajouter(conn, genre, titre, texte, f"/{PAGES[genre]}")
        envoyes.append(genre)
    return envoyes
