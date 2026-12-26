"""Compagnon Jarvis, niveau 1 : règles simples, sans IA, sans réseau.

Les fonctions sont pures : elles reçoivent les données déjà lues et la date du jour, ce qui les
rend faciles à tester. `src/jarvis/donnees.py` fait la lecture en base.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass

# Champs du journal attendus chaque jour : clé en base → libellé affiché.
CHAMPS_ATTENDUS: dict[str, str] = {
    "travail_redige": "le travail rédigé",
    "notions": "les notions apprises",
    "focus_min": "le temps de concentration",
    "lever": "l'heure de lever",
    "coucher": "l'heure de coucher",
}

HEURE_BILAN_DU_SOIR = 20  # à partir de 20 h, Jarvis rappelle de remplir la journée
JOURS_SANS_SPORT = 3
SOMMEIL_MIN_MOYEN = 7 * 60
RETARD_TOLERE = (
    0.2  # un objectif est « en retard » s'il a 20 points d'avance de temps sur ses tâches
)
DATE_LIMITE_PROCHE_J = 14

KINE = "Kiné"


@dataclass(frozen=True)
class Message:
    """Un message du compagnon. Immuable : les règles fabriquent, l'API sérialise."""

    code: str  # identifiant stable de la règle (pour les tests et pour masquer un message)
    niveau: str  # info | attention | alerte
    texte: str
    page: str  # page de l'interface où agir

    def to_dict(self) -> dict:
        """Forme JSON envoyée à l'interface (mêmes clés que les attributs)."""
        return asdict(self)


def champs_remplis(entree: dict | None) -> dict[str, bool]:
    """Pour chaque champ attendu, s'il est rempli. Une chaîne vide compte comme absente."""
    entree = entree or {}
    return {cle: entree.get(cle) not in (None, "") for cle in CHAMPS_ATTENDUS}


def progression(entree: dict | None) -> tuple[int, int]:
    """(champs remplis, champs attendus) : la barre « X champs sur 5 » de l'interface."""
    remplis = champs_remplis(entree)
    return sum(remplis.values()), len(remplis)


def _liste_fr(elements: list[str]) -> str:
    """« a », « a et b », « a, b et c » : énumération française pour les messages."""
    if len(elements) <= 1:
        return "".join(elements)
    return ", ".join(elements[:-1]) + " et " + elements[-1]


def _champs_vides_hier(hier: dict | None) -> list[Message]:
    """Rappelle ce qui manque au journal d'hier (on peut encore le compléter).

    Un seul message, même si plusieurs champs manquent, pour ne pas noyer l'utilisateur.
    """
    manquants = [lib for cle, lib in CHAMPS_ATTENDUS.items() if not champs_remplis(hier)[cle]]
    if not manquants:
        return []
    if len(manquants) == len(CHAMPS_ATTENDUS):
        texte = "Tu n'as rien noté hier. Tu veux compléter ta journée maintenant ?"
    else:
        texte = f"Hier, il manque {_liste_fr(manquants)}. Tu peux encore les ajouter."
    return [Message("hier-incomplet", "attention", texte, "aujourdhui")]


def _bilan_du_soir(aujourdhui: dict | None, maintenant: dt.datetime) -> list[Message]:
    """À partir de `HEURE_BILAN_DU_SOIR`, rappelle de finir la journée si elle est incomplète."""
    fait, total = progression(aujourdhui)
    if maintenant.hour < HEURE_BILAN_DU_SOIR or fait == total:
        return []
    return [
        Message(
            "soir-incomplet",
            "info",
            f"Il est {maintenant:%H:%M}. {fait} champ(s) sur {total} remplis aujourd'hui.",
            "aujourdhui",
        )
    ]


def _sport(seances: list[dict], jour: dt.date) -> list[Message]:
    """Rappel sportif : aucune séance sur 30 jours, ou pas de séance depuis
    `JOURS_SANS_SPORT` jours. Le kiné ne compte pas : c'est du soin, pas de l'entraînement.
    """
    dates = sorted(
        dt.date.fromisoformat(s["date_entry"]) for s in seances if s["categorie"] != KINE
    )
    if not dates:
        return [Message("sport-aucun", "info", "Aucune séance de sport depuis 30 jours.", "sport")]
    ecart = (jour - dates[-1]).days
    if ecart < JOURS_SANS_SPORT:
        return []
    return [
        Message(
            "sport-pause",
            "attention",
            f"Ta dernière séance de sport date de {ecart} jours. On en prévoit une ?",
            "sport",
        )
    ]


def _sommeil(entrees: list[dict]) -> list[Message]:
    """Alerte si la moyenne de sommeil sur 7 jours passe sous 7 h.

    Au moins 3 nuits renseignées, sinon une seule mauvaise nuit ferait une « moyenne ».
    """
    durees = [e["sommeil_min"] for e in entrees if e.get("sommeil_min")]
    if len(durees) < 3:
        return []
    moyenne = sum(durees) / len(durees)
    if moyenne >= SOMMEIL_MIN_MOYEN:
        return []
    h, m = divmod(round(moyenne), 60)
    return [
        Message(
            "sommeil-court",
            "attention",
            f"Tu dors en moyenne {h} h {m:02d} sur 7 jours, sous ton objectif de 7 h.",
            "sport",
        )
    ]


def avancement_objectif(obj: dict, jour: dt.date) -> tuple[float, float | None]:
    """(part des tâches faites, part du temps écoulé jusqu'à la date cible ou None)."""
    total, faites = obj.get("nb_taches") or 0, obj.get("nb_faites") or 0
    part_taches = faites / total if total else 0.0
    if not obj.get("date_cible"):
        return part_taches, None
    debut = dt.date.fromisoformat(str(obj["created_at"])[:10])
    fin = dt.date.fromisoformat(obj["date_cible"])
    duree = max((fin - debut).days, 1)
    return part_taches, min(max((jour - debut).days / duree, 0.0), 1.0)


def _objectifs(objectifs: list[dict], jour: dt.date) -> list[Message]:
    """Objectifs actifs en retard ou dépassés.

    Retard = le temps écoulé vers la date cible dépasse la part de tâches faites de plus de
    `RETARD_TOLERE`. Sans tâche ou sans date cible, impossible de juger : aucun message.
    La page Objectifs (`services.objectifs.etat`) applique exactement la même règle.
    """
    out = []
    for obj in objectifs:
        if obj.get("statut") != "actif":
            continue
        taches, temps = avancement_objectif(obj, jour)
        if temps is None or not obj.get("nb_taches"):
            continue
        if temps >= 1 and taches < 1:
            out.append(
                Message(
                    f"objectif-depasse-{obj['id']}",
                    "alerte",
                    f"« {obj['titre']} » a dépassé sa date cible ({round(taches * 100)} % des tâches faites).",
                    "objectifs",
                )
            )
        elif temps - taches > RETARD_TOLERE:
            out.append(
                Message(
                    f"objectif-retard-{obj['id']}",
                    "attention",
                    f"« {obj['titre']} » : {round(taches * 100)} % des tâches faites pour "
                    f"{round(temps * 100)} % du temps écoulé.",
                    "objectifs",
                )
            )
    return out


def _taches_du_jour(taches: list[dict], jour: dt.date) -> list[Message]:
    """Tâches avec échéance aujourd'hui ou avant, non faites (devoirs et examens compris).

    Un seul message ; niveau « alerte » dès qu'une tâche importante est en retard (devoir, examen,
    priorité 1). Le retard des autres (révisions, petites tâches) ne se signale pas ici.
    """
    a_faire = [
        t
        for t in taches
        if t["statut"] != "fait"
        and (
            t["date_echeance"][:10] == jour.isoformat()
            or (t["important"] and t["date_echeance"][:10] < jour.isoformat())
        )
    ]
    if not a_faire:
        return []
    en_retard = sum(1 for t in a_faire if t["date_echeance"][:10] < jour.isoformat())
    texte = f"{len(a_faire)} tâche(s) à faire aujourd'hui"
    texte += f", dont {en_retard} en retard." if en_retard else "."
    return [Message("taches-du-jour", "alerte" if en_retard else "info", texte, "objectifs")]


def _pilote(programmes: list[dict], jour: dt.date) -> list[Message]:
    """Programmes cadets dont la candidature ferme dans `DATE_LIMITE_PROCHE_J` jours.

    Les programmes acceptés, refusés ou fermés sont ignorés. La page Pilote affiche le même
    badge avec la même règle (`services.pilote.tableau`).
    """
    out = []
    for p in programmes:
        if not p.get("date_limite") or p.get("statut") in ("Accepté", "Refusé", "Fermé"):
            continue
        j = (dt.date.fromisoformat(p["date_limite"]) - jour).days
        if 0 <= j <= DATE_LIMITE_PROCHE_J:
            out.append(
                Message(
                    f"pilote-{p['id']}",
                    "alerte",
                    f"{p['nom']} : clôture des candidatures dans {j} jour(s).",
                    "pilote",
                )
            )
    return out


_ORDRE = {"alerte": 0, "attention": 1, "info": 2}


def messages(donnees: dict, maintenant: dt.datetime) -> list[Message]:
    """Messages du compagnon, les plus urgents d'abord.

    `donnees` : aujourdhui, hier (entrées du journal ou None), semaine (entrées des 7 derniers
    jours), seances (séances des 30 derniers jours), objectifs, taches, programmes.
    """
    jour = maintenant.date()
    out = [
        *_taches_du_jour(donnees.get("taches", []), jour),
        *_pilote(donnees.get("programmes", []), jour),
        *_objectifs(donnees.get("objectifs", []), jour),
        *_champs_vides_hier(donnees.get("hier")),
        *_bilan_du_soir(donnees.get("aujourdhui"), maintenant),
        *_sport(donnees.get("seances", []), jour),
        *_sommeil(donnees.get("semaine", [])),
    ]
    return sorted(out, key=lambda m: _ORDRE[m.niveau])


def repondre(question: str, msgs: list[Message]) -> str:
    """Réponse du niveau 1 dans la barre de discussion : un résumé des relances, sans IA."""
    if not msgs:
        return "Tout est à jour. Rien à signaler pour l'instant."
    lignes = [f"- {m.texte}" for m in msgs[:5]]
    intro = "Je fonctionne pour l'instant sans IA. Voici ce que je vois :"
    return intro + "\n" + "\n".join(lignes)
