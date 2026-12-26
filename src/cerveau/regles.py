"""Règles de Jarvis : un petit système expert, explicite, sans IA et testé.

Claude trie bien le texte libre, mais il lui arrive de se tromper sur les petits cas qui comptent
pour le plan du jour : un cours ou un kiné à heure fixe compris comme une tâche ou une séance, un
« demain » écrit à minuit compté un jour trop loin. Ces cas suivent des règles simples : elles
sont écrites ici une fois, et servent à trois endroits.

1. **Avant Claude** (`rendez_vous_de_la_ligne`) : une ligne qui n'est faite que de créneaux
   (« cours de AI05 de 8 à 11h puis kiné à 11h ») devient des rendez-vous, sans attendre l'IA.
2. **Pour Claude** (`consigne`) : les mêmes règles, en clair, ajoutées à sa consigne de tri.
3. **Après Claude** (`corriger`) : sa proposition est rectifiée si elle enfreint une règle.

Les règles de planning (`R-TRAJET`, `R-CONFLIT`, `R-MATIN`, `R-COUVRE-FEU`,
`R-REVISIONS`) sont appliquées par
`src/services/planificateur.py`, `journee.py` et `revisions.py`.

Les heures et délais que Tim peut changer sont dans `REGLAGES`, ses choix dans la table
`regles_valeurs` (discussion : « rien avant midi »).

Ajouter une règle : l'écrire dans REGLES (texte montré à Claude et dans Système), la coder ici
(ou dans le planificateur), et la tester dans tests/test_regles.py.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from dataclasses import dataclass

HEURE_NUIT = 5  # avant 5 h, la journée d'avant n'est pas finie pour Tim
TRAJET_MIN = 20  # minutes de trajet avant et après un rendez-vous à l'extérieur
DUREE_RDV_DEFAUT = 60  # rendez-vous sans heure de fin


@dataclass(frozen=True)
class Regle:
    code: str
    nom: str
    quand: str
    alors: str


REGLES: tuple[Regle, ...] = (
    Regle(
        "R-NUIT",
        "La nuit, « demain » est le jour qui commence",
        "Une note écrite entre minuit et 5 h.",
        "« demain » désigne le jour qui commence (pas le surlendemain) ; un créneau sans date "
        "(« cours de 8 à 11h ») est pour ce jour-là.",
    ),
    Regle(
        "R-CRENEAU",
        "Un créneau à heure fixe est un rendez-vous",
        "Un cours, un TD, un TP, un partiel, un kiné, un médecin, une réunion… avec une heure.",
        "C'est un rendez-vous (avec son heure de début et de fin), jamais une tâche ni une "
        "séance : le plan du jour le contourne.",
    ),
    Regle(
        "R-ENCHAINEMENT",
        "« puis », « ensuite », « et » séparent les créneaux",
        "Plusieurs créneaux dans une phrase (« cours de 8 à 11h puis kiné à 11h »).",
        "Un rendez-vous par créneau.",
    ),
    Regle(
        "R-SEANCE-A-VENIR",
        "Une séance à venir est un rendez-vous",
        "Une séance (kiné, sport) avec une heure, ou pour un jour suivant.",
        "C'est un rendez-vous : seule une séance que Tim décrit comme faite va dans le journal.",
    ),
    Regle(
        "R-TACHE-A-HEURE",
        "Une tâche à heure fixe est un rendez-vous",
        "Une tâche proposée avec une heure.",
        "Elle devient un rendez-vous : sinon l'heure serait perdue et le plan placerait autre "
        "chose dessus.",
    ),
    Regle(
        "R-TRAJET",
        "Du temps de trajet autour des rendez-vous à l'extérieur",
        "Un rendez-vous de santé (kiné, médecin, dentiste…) dans le plan du jour.",
        f"{TRAJET_MIN} min libres avant et après, au lieu de 10.",
    ),
    Regle(
        "R-CONFLIT",
        "Un nouveau rendez-vous refait le plan",
        "Un rendez-vous ajouté (note validée, agenda, iPhone) chevauche une session à venir.",
        "Le plan du jour est refait aussitôt (les sessions passées restent, celles retirées "
        "ne reviennent pas).",
    ),
    Regle(
        "R-MATIN",
        "Pas de session avant l'heure de début",
        "Une session de travail dans le plan du jour.",
        "Jamais placée avant 8 h, ou l'heure choisie.",
    ),
    Regle(
        "R-COUVRE-FEU",
        "Pas de révision le soir",
        "Une séance de révision dans le plan du jour.",
        "Jamais placée après 20 h 30, ou l'heure choisie.",
    ),
    Regle(
        "R-REVISIONS",
        "Le plan de révisions suit ce qui est vraiment fait",
        "Chaque matin à 6 h, si des séances n'ont pas été faites.",
        "Elles ne s'empilent pas : les créneaux restants vont d'abord aux UV les plus en retard "
        "sur le plan, et ce qui ne rentre plus est affiché dans École.",
    ),
    Regle(
        "R-RETARD",
        "Une alerte de retard seulement pour ce qui compte",
        "Une échéance passée sans être faite.",
        "Alerte pour un devoir, un examen ou une priorité 1. Une séance de révision ratée ressort "
        "dans les tendances du Bilan, une petite tâche attend dans « Pas faites ».",
    ),
)

_PLANNING = ("R-TRAJET", "R-CONFLIT", "R-MATIN", "R-COUVRE-FEU", "R-REVISIONS", "R-RETARD")


def consigne() -> str:
    """Règles pour la consigne de tri de Claude (celles qui concernent le tri)."""
    utiles = [r for r in REGLES if r.code not in _PLANNING]
    return "Règles de Jarvis (prioritaires) :\n" + "\n".join(
        f"- {r.nom} : {r.quand} → {r.alors}" for r in utiles
    )


# ── R-NUIT ─────────────────────────────────────────────────────────────────────


def references(jour: dt.date, maintenant: dt.datetime | None) -> tuple[dt.date, dt.date]:
    """(référence des mots relatifs, jour d'un créneau sans date) pour une note du `jour` écrite
    à `maintenant`. De jour : (jour, jour). La nuit (R-NUIT) : (veille, jour), donc « demain »
    tombe sur le jour qui commence."""
    if maintenant is not None and maintenant.date() == jour and maintenant.hour < HEURE_NUIT:
        return jour - dt.timedelta(days=1), jour
    return jour, jour


# ── R-CRENEAU et R-ENCHAINEMENT : rendez-vous reconnus sans IA ──────────────────

_SANTE = (
    r"kin[ée](?:sith[ée]rapeute)?|m[ée]decin|docteur|dentiste|ost[ée]o(?:pathe)?|ophtalmo(?:logue)?|"
    r"orthodontiste|orthophoniste|psy(?:chologue|chiatre)?|dermato(?:logue)?|radio(?:logie)?|"
    r"prise de sang|vaccin|infirmi[eè]re?"
)
_SUJETS = re.compile(
    rf"\b(?P<cours>cours|td|tp|amphi|partiel|exam(?:en)?)\b|\b(?P<sante>{_SANTE})\b|"
    r"\b(?P<rdv>rdv|rendez[- ]vous|r[ée]union|entretien|visio)\b",
    re.I,
)
TRAJET = re.compile(rf"\b(?:{_SANTE})\b", re.I)
_CODE = re.compile(r"\b([A-Za-z]{2}\d{2})\b")
_H = r"(?<![\w:])([01]?\d|2[0-3])"
# « de 8 à 11h », « de 8h à 11h30 », « 14h-15h » : la première heure peut se passer de « h »
_PLAGE = re.compile(
    rf"(?:\bde\s+)?{_H}(?:\s*[h:]\s*([0-5]\d)?)?\s*(?:-|–|à|a|jusqu'à)\s*{_H}\s*[h:]\s*([0-5]\d)?(?![\w:])",
    re.I,
)
# « à 11h », « vers 9h30 », « 14:00 »
_SEULE = re.compile(rf"(?:\b(?:à|a|vers|dès|des)\s+)?{_H}\s*[h:]\s*([0-5]\d)?(?![\w:])", re.I)
_SEPARATEURS = re.compile(r"\s*(?:[,;]|\bpuis\b|\bensuite\b|\bet\b|\bavant\b|\baprès\b)\s*", re.I)
# Mots qui n'apportent rien au titre d'un rendez-vous
_VIDES = re.compile(
    r"\b(?:j'ai|j’ai|je|il y a|y a|ai|un|une|le|la|les|du|de|d'|d’|des|au|à|a|chez|avec|mon|ma|"
    r"mes|rendez[- ]vous|rdv|demain|aujourd'hui|aujourd’hui|ce|matin|midi|soir|après-midi)\b",
    re.I,
)


@dataclass(frozen=True)
class Creneau:
    titre: str
    heure: str
    heure_fin: str | None


def _hh(h: str, m: str | None) -> str:
    return f"{int(h):02d}:{m or '00'}"


def _creneau(segment: str) -> Creneau | None:
    """Un morceau de phrase → un créneau, s'il a un sujet de rendez-vous et une heure."""
    sujet = _SUJETS.search(segment)
    if not sujet:
        return None
    if m := _PLAGE.search(segment):
        heure, fin = _hh(m[1], m[2]), _hh(m[3], m[4])
        if fin <= heure:
            return None
    elif m := _SEULE.search(segment):
        heure, fin = _hh(m[1], m[2]), None
    else:
        return None
    if sujet["cours"]:
        code = _CODE.search(segment)
        mot = sujet["cours"].lower()
        nom = {"td": "TD", "tp": "TP", "exam": "Examen", "examen": "Examen"}.get(
            mot, mot.capitalize()
        )
        titre = f"{nom} {code[1].upper()}" if code else nom
    else:
        reste = segment[: m.start()] + " " + segment[m.end() :]
        reste = re.sub(r"\s{2,}", " ", _VIDES.sub(" ", reste)).strip(" ,;:-")
        titre = reste[:1].upper() + reste[1:] if reste else "Rendez-vous"
    return Creneau(titre, heure, fin)


def creneaux(ligne: str) -> list[Creneau] | None:
    """Créneaux d'une ligne qui n'est faite QUE de créneaux (R-CRENEAU, R-ENCHAINEMENT), sinon
    None : une ligne mêlée (« kiné à 11h, j'ai bien dormi ») reste pour Claude."""
    morceaux = [m for m in _SEPARATEURS.split(ligne) if m and m.strip(" .!")]
    trouves = [_creneau(m) for m in morceaux]
    # « kiné de 11 à 12h » ne doit pas être coupé en deux par « à » : seuls les séparateurs le font
    if not trouves or any(c is None for c in trouves):
        return None
    return trouves  # type: ignore[return-value]


# ── Après Claude : R-SEANCE-A-VENIR, R-TACHE-A-HEURE, R-CRENEAU ─────────────────


def corriger(p: dict, jour: dt.date) -> dict:
    """Proposition vérifiée de Claude → la même, rectifiée par les règles. `jour` : jour de la note.

    - une séance avec une heure, ou datée après le jour de la note, devient un rendez-vous ;
    - une tâche avec une heure devient un rendez-vous ;
    - une tâche dont le titre est un créneau (« Cours AI05 », « Kiné ») et qui a une heure aussi.
    """
    if p["type"] == "seance" and (p.get("heure") or (p.get("echeance") or "") > jour.isoformat()):
        return {**p, "type": "rdv", "fait": False, "axe": None, "details": None}
    if p["type"] == "tache" and p.get("heure"):
        return {**p, "type": "rdv", "fait": False, "genre": None}
    return p


# ── Planning : R-TRAJET ────────────────────────────────────────────────────────


def marge(titre: str | None) -> int:
    """Minutes à garder libres avant et après un rendez-vous (R-TRAJET), au-delà du battement."""
    return TRAJET_MIN if titre and TRAJET.search(titre) else 0


# ── Règles que Tim peut changer ────────────────────────────────────────────────


@dataclass(frozen=True)
class Reglage:
    nom: str
    genre: str  # « heure » (HH:MM), « jours » ou « minutes » (nombre entier)
    defaut: str


REGLAGES: dict[str, Reglage] = {
    "debut_plan": Reglage("Pas de session de travail avant", "heure", "08:00"),
    "fin_plan": Reglage("Pas de session de travail après", "heure", "22:00"),
    "couvre_feu": Reglage("Pas de révision après", "heure", "20:30"),
    "session_max": Reglage("Session de travail de", "minutes", "120"),
    "silence_jours": Reglage("Relance si rien n'est noté depuis", "jours", "3"),
    "sommeil_jours": Reglage("Relance si le sommeil manque depuis", "jours", "3"),
}


class ReglageInvalide(ValueError):
    """Saisie refusée ; le message est montré tel quel."""


def lire_reglage(cle: str, brut: str) -> str:
    """Valeur vérifiée et mise en forme (« 12h » → « 12:00 »)."""
    if cle not in REGLAGES:
        raise ReglageInvalide("Cette règle ne se règle pas.")
    texte = brut.strip().lower()
    if REGLAGES[cle].genre == "heure":
        m = re.fullmatch(r"([01]?\d|2[0-3])\s*[h:]\s*([0-5]\d)?", texte)
        if not m:
            raise ReglageInvalide("Heure attendue, par exemple 12:00.")
        return _hh(m[1], m[2])
    m = re.fullmatch(r"(\d{1,3})\s*(?:jours?|min(?:utes)?)?", texte)
    bas, haut = (1, 30) if REGLAGES[cle].genre == "jours" else (25, 240)
    if not m or not bas <= int(m[1]) <= haut:
        raise ReglageInvalide(f"Nombre de {REGLAGES[cle].genre} attendu, de {bas} à {haut}.")
    return str(int(m[1]))


def en_clair(cle: str, valeur: str) -> str:
    """« Pas de session de travail avant 12:00 », « Session de travail de 45 min au plus »."""
    r = REGLAGES[cle]
    if r.genre == "minutes":
        return f"{r.nom} {valeur} min au plus"
    if r.genre == "jours":
        return f"{r.nom} {valeur} jour{'s' if int(valeur) > 1 else ''}"
    return f"{r.nom} {valeur}"


def reglage(conn: sqlite3.Connection, cle: str) -> str:
    """Valeur choisie par Tim, sinon celle par défaut."""
    r = conn.execute("SELECT valeur FROM regles_valeurs WHERE cle = ?", (cle,)).fetchone()
    return r[0] if r else REGLAGES[cle].defaut


def regler(conn: sqlite3.Connection, cle: str, brut: str) -> tuple[str, bool]:
    """Change une règle (vide : retour à la valeur par défaut). (valeur, si elle a changé)."""
    avant = reglage(conn, cle) if cle in REGLAGES else None
    if cle in REGLAGES and not brut.strip():
        conn.execute("DELETE FROM regles_valeurs WHERE cle = ?", (cle,))
        return REGLAGES[cle].defaut, avant != REGLAGES[cle].defaut
    valeur = lire_reglage(cle, brut)
    bornes = {c: reglage(conn, c) for c in ("debut_plan", "fin_plan")} | {cle: valeur}
    if bornes["debut_plan"] >= bornes["fin_plan"]:
        raise ReglageInvalide("Le plan doit commencer avant de finir.")
    conn.execute(
        "INSERT INTO regles_valeurs (cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET "
        "valeur = excluded.valeur, maj_le = datetime('now', 'localtime')",
        (cle, valeur),
    )
    return valeur, valeur != avant


def reglages(conn: sqlite3.Connection) -> list[dict]:
    return [
        {"cle": c, "nom": r.nom, "genre": r.genre, "valeur": reglage(conn, c), "defaut": r.defaut}
        for c, r in REGLAGES.items()
    ]
