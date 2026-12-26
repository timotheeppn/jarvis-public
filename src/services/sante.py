"""Données de l'app Santé de l'iPhone : lecture de l'export, import, annulation et affichage.

L'export (zip, ou `export.xml`) se fait depuis l'app Santé. Il est lu en flux et ramené à une valeur
par jour et par mesure ; le détail à la minute n'entre jamais dans la base.

- **Jours** : heure locale de Jarvis. L'export écrit toutes ses heures avec le décalage du jour de
  l'export : elles passent par UTC, sinon l'été est décalé d'une heure.
- **iPhone et montre** comptent les mêmes pas. Pour les totaux, chaque heure ne garde que la source
  qui a le plus compté pendant cette heure ; on n'additionne jamais deux appareils. Une mesure à
  cheval sur deux heures est partagée selon le temps passé dans chacune.
- **Relancer** un export plus récent complète et corrige les jours. Un export plus ancien ne fait
  que remplir les jours absents.
- **Journal** : séances et pesées ne vont que là où Tim n'a rien noté. `sante_journal` garde ce qui
  a été écrit, pour ne pas le refaire et pour pouvoir l'annuler.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from statistics import mean, median
from typing import IO
from xml.parsers import expat

from src.core.tz import tz
from src.repositories import journal as journal_repo
from src.repositories import sante as depot
from src.services import journal as journal_svc


class ExportIllisible(ValueError):
    """Fichier refusé ; le message est montré tel quel."""


@dataclass(frozen=True)
class Mesure:
    cle: str
    nom: str
    unite: str
    total: bool  # vrai : somme du jour ; faux : moyenne des relevés du jour
    decimales: int
    unites: dict[str, float]  # unité de l'export → facteur vers `unite`


_KCAL = {"kcal": 1, "Cal": 1, "kJ": 1 / 4.184}
MESURES = {
    "StepCount": Mesure("pas", "Pas", "pas", True, 0, {"count": 1}),
    "DistanceWalkingRunning": Mesure(
        "distance", "Marche et course", "km", True, 2, {"km": 1, "m": 0.001, "mi": 1.609344}
    ),
    "ActiveEnergyBurned": Mesure("calories", "Calories actives", "kcal", True, 0, _KCAL),
    "AppleExerciseTime": Mesure("exercice", "Exercice", "min", True, 0, {"min": 1}),
    "RestingHeartRate": Mesure("fc_repos", "Cœur au repos", "bpm", False, 0, {"count/min": 1}),
    "HeartRateVariabilitySDNN": Mesure(
        "variabilite", "Variabilité cardiaque", "ms", False, 0, {"ms": 1}
    ),
    "VO2Max": Mesure("vo2max", "VO2 max", "mL/kg/min", False, 1, {"mL/min·kg": 1}),
}
_KG = {"kg": 1, "g": 0.001, "lb": 0.45359237}
# Type de séance de l'export → (catégorie du journal, détail). Le reste : « Autre ».
SEANCES = {
    "Running": ("Plein air · piste", "Course à pied"),
    "Cycling": ("Plein air · vélo", "Vélo"),
    "Swimming": ("Piscine", "Natation"),
    "TraditionalStrengthTraining": ("Salle de musculation", "Musculation"),
    "FunctionalStrengthTraining": ("Salle de musculation", "Renforcement"),
    "Walking": ("Autre", "Marche"),
    "Tennis": ("Autre", "Tennis"),
    "Rowing": ("Autre", "Rameur"),
}
ORIGINE = "app Santé"
HEURE = 3600


@dataclass
class Seance:
    debut: int
    fin: int
    type: str
    minutes: float
    source: str


@dataclass
class Export:
    export_le: int
    jours: list[dict] = field(default_factory=list)  # date, mesure, valeur, unite, source
    seances: list[Seance] = field(default_factory=list)
    pesees: list[tuple[int, float]] = field(default_factory=list)  # (secondes UTC, kg)
    resumes: dict[tuple[str, str], float] = field(default_factory=dict)  # (date, mesure) → valeur
    ignores: Counter = field(default_factory=Counter)


def _instant(texte: str) -> int:
    """« 2026-01-05 07:30:00 +0100 » → secondes UTC."""
    return int(dt.datetime.strptime(texte, "%Y-%m-%d %H:%M:%S %z").timestamp())


@cache
def _jour_de_l_heure(heure: int) -> str:
    return dt.datetime.fromtimestamp(heure * HEURE, tz()).date().isoformat()


def _jour(instant: int) -> str:
    return _jour_de_l_heure(instant // HEURE)


def _appareil(nom: str) -> str:
    """Nom générique : « Apple Watch de X » → « Apple Watch » (pas de prénom en base)."""
    nom = nom.replace("\xa0", " ")
    return next((a for a in ("Apple Watch", "iPhone") if a in nom), nom)


def par_heure(debut: int, fin: int, valeur: float) -> Iterator[tuple[int, float]]:
    """Partage une mesure entre les heures qu'elle traverse, selon le temps passé dans chacune."""
    if fin <= debut:
        yield debut // HEURE, valeur
        return
    for h in range(debut // HEURE, (fin - 1) // HEURE + 1):
        commun = min(fin, (h + 1) * HEURE) - max(debut, h * HEURE)
        yield h, valeur * commun / (fin - debut)


def totaux(par_source: dict[str, dict[int, float]]) -> dict[str, tuple[float, set[str]]]:
    """{source: {heure: valeur}} → {jour: (total, sources gardées)} : la source la plus haute de
    chaque heure, jamais la somme de deux appareils."""
    heures: dict[int, tuple[float, str]] = {}
    for source, valeurs in par_source.items():
        for h, v in valeurs.items():
            if h not in heures or v > heures[h][0]:
                heures[h] = (v, source)
    jours: dict[str, tuple[float, set[str]]] = {}
    for h, (v, source) in heures.items():
        total, sources = jours.setdefault(_jour_de_l_heure(h), (0.0, set()))
        sources.add(_appareil(source))
        jours[_jour_de_l_heure(h)] = (total + v, sources)
    return jours


@contextmanager
def _ouvrir(chemin: Path) -> Iterator[IO[bytes]]:
    if not zipfile.is_zipfile(chemin):
        with chemin.open("rb") as f:
            yield f
        return
    with zipfile.ZipFile(chemin) as z:
        # « export.xml », ou « exportation.xml » selon la langue du téléphone ; pas la version CDA
        noms = [
            n
            for n in z.namelist()
            if n.endswith(".xml") and n.count("/") <= 1 and not n.endswith("_cda.xml")
        ]
        if len(noms) != 1:
            raise ExportIllisible("Ce zip ne ressemble pas à un export de l'app Santé.")
        with z.open(noms[0]) as f:
            yield f


def lire_export(chemin: Path) -> Export:
    """Lit l'export en flux (il peut peser plusieurs Go) et le ramène à des valeurs par jour."""
    sommes: dict[str, dict[str, dict[int, float]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(float))
    )
    releves: dict[tuple[str, str], list[float]] = defaultdict(list)
    sources: dict[tuple[str, str], set[str]] = defaultdict(set)
    export = Export(export_le=0)
    racine = []

    def mesure(a: dict) -> None:
        type_ = a["type"].removeprefix("HKQuantityTypeIdentifier")
        m = MESURES.get(type_)
        if m is None and type_ != "BodyMass":
            return
        facteur = (m.unites if m else _KG).get(a.get("unit", ""))
        if facteur is None:
            export.ignores[f"{type_} (unité inconnue)"] += 1
            return
        debut, valeur = _instant(a["startDate"]), float(a["value"]) * facteur
        if m is None:
            export.pesees.append((debut, valeur))
        elif m.total:
            heures = sommes[m.cle][a["sourceName"]]
            for h, part in par_heure(debut, _instant(a["endDate"]), valeur):
                heures[h] += part
        else:
            releves[_jour(debut), m.cle].append(valeur)
            sources[_jour(debut), m.cle].add(_appareil(a["sourceName"]))

    def seance(a: dict) -> None:
        debut, fin = _instant(a["startDate"]), _instant(a["endDate"])
        minutes = (
            float(a["duration"])
            if a.get("durationUnit") == "min" and a.get("duration")
            else (fin - debut) / 60
        )
        type_ = a["workoutActivityType"].removeprefix("HKWorkoutActivityType")
        export.seances.append(Seance(debut, fin, type_, minutes, _appareil(a["sourceName"])))

    def resume(a: dict) -> None:
        jour = a.get("dateComponents", "")
        facteur = _KCAL.get(a.get("activeEnergyBurnedUnit", ""))
        if facteur and a.get("activeEnergyBurned"):
            export.resumes[jour, "calories"] = float(a["activeEnergyBurned"]) * facteur
        if a.get("appleExerciseTime"):
            export.resumes[jour, "exercice"] = float(a["appleExerciseTime"])

    def element(nom: str, a: dict) -> None:
        if not racine:
            racine.append(nom)
            if nom != "HealthData":
                raise ExportIllisible("Ce fichier n'est pas un export de l'app Santé.")
        try:
            if nom == "Record":
                mesure(a)
            elif nom == "Workout":
                seance(a)
            elif nom == "ActivitySummary":
                resume(a)
            elif nom == "ExportDate":
                export.export_le = _instant(a["value"])
        except (KeyError, ValueError) as exc:
            if isinstance(exc, ExportIllisible):
                raise
            export.ignores[f"{nom} illisible"] += 1

    def entite(*_: object) -> None:
        raise ExportIllisible("Fichier refusé : il déclare des entités XML.")

    analyseur = expat.ParserCreate()
    analyseur.StartElementHandler = element
    analyseur.EntityDeclHandler = entite
    try:
        with _ouvrir(chemin) as f:
            analyseur.ParseFile(f)
    except (expat.ExpatError, zipfile.BadZipFile) as exc:
        raise ExportIllisible(f"Export abîmé ou incomplet ({exc}).") from exc
    if not export.export_le:
        raise ExportIllisible("Export sans date : fichier incomplet ?")

    for m in MESURES.values():
        if m.total:
            valeurs = totaux(sommes.pop(m.cle, {}))
        else:
            valeurs = {
                j: (mean(v), sources[j, cle]) for (j, cle), v in releves.items() if cle == m.cle
            }
        export.jours += [
            {
                "date": jour,
                "mesure": m.cle,
                "valeur": round(valeur, m.decimales),
                "unite": m.unite,
                "source": " + ".join(sorted(src)),
            }
            for jour, (valeur, src) in valeurs.items()
        ]
    return export


def ecarts_resumes(export: Export) -> dict[str, dict]:
    """Nos totaux face aux résumés d'activité calculés par l'iPhone : écart relatif en %, sans
    aucune valeur mesurée. Le jour de l'export, incomplet, est laissé de côté."""
    ecarts: dict[str, list[float]] = defaultdict(list)
    for j in export.jours:
        reference = export.resumes.get((j["date"], j["mesure"]))
        if reference and j["date"] != _jour(export.export_le):
            ecarts[j["mesure"]].append(100 * (j["valeur"] - reference) / reference)
    return {
        cle: {
            "jours": len(e),
            "ecart_median_pct": round(median(e), 1),
            "jours_a_moins_de_5_pct": sum(abs(x) <= 5 for x in e),
        }
        for cle, e in ecarts.items()
    }


# ── Import et annulation ─────────────────────────────────────────────────────


def _contenu(s: dict) -> tuple:
    return s["categorie"], s["duree_min"], s["notes"]


def _meme_moment(a: dict, debut: int, fin: int) -> bool:
    """Deux séances qui se recouvrent sur au moins la moitié de la plus courte : la même, notée par
    la montre et par une application."""
    commun = min(a["fin"], fin) - max(a["debut"], debut)
    return commun > 0 and 2 * commun >= min(a["fin"] - a["debut"], fin - debut)


def _sport_deja_note(conn: sqlite3.Connection, jour: str, importees: list[dict]) -> bool:
    """Tim a-t-il noté lui-même du sport, ou « pas de sport », ce jour-là ? Le kiné est à part."""
    entree = journal_repo.lire(conn, jour) or {}
    if entree.get("sans_sport") or entree.get("sport_type") or entree.get("sport_min"):
        return True
    notees = Counter(
        _contenu(s) for s in journal_repo.seances(conn, jour) if s["categorie"] != journal_svc.KINE
    )
    return bool(notees - Counter(_contenu(t) for t in importees if t["date_entry"] == jour))


def importer(conn: sqlite3.Connection, export: Export) -> dict[str, Counter]:
    """Écrit l'export dans la base ; renvoie des nombres seulement, par mesure et pour le journal."""
    comptes: dict[str, Counter] = defaultdict(Counter)
    connus = {(j["date"], j["mesure"]): j for j in depot.jours(conn)}
    a_ecrire = []
    for j in export.jours:
        avant = connus.get((j["date"], j["mesure"]))
        if avant and all(avant[c] == j[c] for c in ("valeur", "unite", "source")):
            comptes[j["mesure"]]["inchangés"] += 1
        elif avant and avant["export_le"] > export.export_le:
            comptes[j["mesure"]]["gardés (export plus récent)"] += 1
        else:
            comptes[j["mesure"]]["mis à jour" if avant else "ajoutés"] += 1
            a_ecrire.append({**j, "export_le": export.export_le})
    depot.ecrire_jours(conn, a_ecrire)
    _importer_seances(conn, export.seances, comptes["seances"])
    _importer_pesees(conn, export.pesees, comptes["pesees"])
    return dict(comptes)


def _importer_seances(conn: sqlite3.Connection, seances: list[Seance], compte: Counter) -> None:
    traces = [t for t in depot.traces(conn) if t["genre"] == "seance"]
    deja = len(traces)
    # la montre d'abord : elle l'emporte sur l'application qui a noté la même sortie
    for s in sorted(seances, key=lambda s: (s.source != "Apple Watch", s.debut)):
        jour, minutes = _jour(s.debut), round(s.minutes)
        meme = next((i for i, t in enumerate(traces) if _meme_moment(t, s.debut, s.fin)), None)
        if meme is not None:
            compte["déjà importées" if meme < deja else "en double dans l'export"] += 1
        elif not 1 <= minutes <= 600:
            compte["durée hors limites"] += 1
        elif _sport_deja_note(conn, jour, traces):
            compte["jour déjà noté à la main"] += 1
        else:
            categorie, detail = SEANCES.get(s.type, ("Autre", "Séance"))
            trace = {
                "genre": "seance",
                "debut": s.debut,
                "fin": s.fin,
                "date_entry": jour,
                "categorie": categorie,
                "duree_min": minutes,
                "notes": f"{detail} ({ORIGINE})",
                "jour_cree": int(depot.creer_jour(conn, jour)),
            }
            journal_repo.ajouter_seance(conn, jour, trace)
            depot.ajouter_trace(conn, trace)
            traces.append(trace)
            compte["ajoutées"] += 1


def _importer_pesees(
    conn: sqlite3.Connection, pesees: list[tuple[int, float]], compte: Counter
) -> None:
    faits = {t["date_entry"] for t in depot.traces(conn) if t["genre"] == "poids"}
    dernieres = {_jour(instant): (instant, kg) for instant, kg in sorted(pesees)}
    compte["en double dans l'export"] += len(pesees) - len(dernieres)
    for jour, (instant, kg) in dernieres.items():
        if jour in faits:
            compte["déjà importées"] += 1
        elif (journal_repo.lire(conn, jour) or {}).get("poids_kg") is not None:
            compte["jour déjà noté à la main"] += 1
        elif not 20 <= kg <= 400:  # mêmes bornes que la saisie (journal._reel)
            compte["valeur peu plausible"] += 1
        else:
            cree = depot.creer_jour(conn, jour)
            depot.ecrire_poids(conn, jour, round(kg, 1))
            depot.ajouter_trace(
                conn,
                {
                    "genre": "poids",
                    "debut": instant,
                    "fin": instant,
                    "date_entry": jour,
                    "poids_kg": round(kg, 1),
                    "jour_cree": int(cree),
                },
            )
            compte["ajoutées"] += 1


def annuler(conn: sqlite3.Connection) -> Counter:
    """Retire tout ce que les imports ont écrit. Une séance ou une pesée corrigée depuis par Tim
    est à lui : elle reste."""
    compte: Counter = Counter()
    traces = depot.traces(conn)
    for t in traces:
        jour = t["date_entry"]
        if t["genre"] == "poids":
            intacte = (journal_repo.lire(conn, jour) or {}).get("poids_kg") == t["poids_kg"]
            if intacte:
                depot.ecrire_poids(conn, jour, None)
        else:
            ids = [s["id"] for s in journal_repo.seances(conn, jour) if _contenu(s) == _contenu(t)]
            intacte = bool(ids)
            if intacte:
                journal_repo.supprimer_seance(conn, ids[0])
        nom = "pesées" if t["genre"] == "poids" else "séances"
        compte[f"{nom} retirées" if intacte else f"{nom} modifiées ou effacées depuis"] += 1
    for jour in {t["date_entry"] for t in traces if t["jour_cree"]}:
        entree = journal_repo.lire(conn, jour) or {}
        if not any(entree.get(c) for c in journal_repo.COLONNES) and not journal_repo.seances(
            conn, jour
        ):
            journal_repo.supprimer(conn, jour)
            compte["jours vides retirés"] += 1
    compte["valeurs quotidiennes retirées"] = depot.vider(conn)
    return compte


# ── Affichage ────────────────────────────────────────────────────────────────


def _moyennes(jours: list[dict], longueur: int, decimales: int) -> list[dict]:
    """Moyenne par jour mesuré, par mois (`longueur` 7) ou par an (4), du plus ancien au plus récent."""
    groupes: dict[str, list[float]] = defaultdict(list)
    for j in jours:
        groupes[j["date"][:longueur]].append(j["valeur"])
    return [
        {"periode": p, "valeur": round(mean(v), decimales), "jours": len(v)}
        for p, v in sorted(groupes.items())
    ]


def tableau(conn: sqlite3.Connection) -> dict:
    """Par mesure importée : dernière valeur, moyennes par mois et par an (page Santé)."""
    par_mesure: dict[str, list[dict]] = defaultdict(list)
    for j in depot.jours(conn):
        par_mesure[j["mesure"]].append(j)
    mesures = []
    for m in MESURES.values():
        if not (jours := par_mesure.get(m.cle)):
            continue
        mesures.append(
            {
                "cle": m.cle,
                "nom": m.nom,
                "unite": m.unite,
                "decimales": m.decimales,
                "derniere": {c: jours[-1][c] for c in ("date", "valeur", "source")},
                "mois": _moyennes(jours, 7, m.decimales),
                "annees": _moyennes(jours, 4, m.decimales),
            }
        )
    return {"mesures": mesures}
