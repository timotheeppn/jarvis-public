"""Journal quotidien (fork Jarvis) : validation des saisies et résumés.

Champs suivis chaque jour : travail rédigé, notions apprises, séances de sport (plusieurs par
jour, par catégorie), temps de concentration, poids, avancée du projet NLH, heure de lever (ce
matin) et heure de coucher (ce soir).

Sommeil : rangé sur le jour du réveil. sommeil(J) = coucher(J-1) → lever(J). Enregistrer un jour
recalcule donc son sommeil et celui du lendemain (dont il porte le coucher de la veille).
"""

from __future__ import annotations

import datetime as dt
import re
from statistics import mean

from src.core.tz import secondes_reelles
from src.database.connection import db_session
from src.repositories import journal as repo

_HEURE = re.compile(r"^([01]?\d|2[0-3])[:hH]([0-5]\d)$")


# Catégories de séance. Le kiné est suivi à part : il ne compte pas dans le temps de sport.
CATEGORIES_SPORT = (
    "Salle de musculation",
    "Plein air · piste",
    "Plein air · vélo",
    "Plein air · street workout",
    "Piscine",
    "Kiné",
    "Autre",
)
KINE = "Kiné"


class SaisieInvalide(ValueError):
    """Valeur saisie refusée ; le message est montré tel quel à l'utilisateur (en français)."""

    pass


def parse_heure(valeur: str | None) -> str | None:
    """« 23:30 », « 7h05 » → « HH:MM » ; vide → None."""
    if valeur is None or not str(valeur).strip():
        return None
    m = _HEURE.match(str(valeur).strip())
    if not m:
        raise SaisieInvalide(f"Heure invalide : {valeur!r} (format attendu 23:30 ou 7h05)")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def duree_sommeil(
    coucher: str | None, lever: str | None, jour: dt.date | None = None
) -> int | None:
    """Minutes entre un coucher (la veille au soir, ou après minuit) et le lever qui suit. Avec le
    `jour` du lever, la nuit du changement d'heure est comptée juste (une heure de moins ou de plus)."""
    if not coucher or not lever:
        return None
    h1, m1 = map(int, coucher.split(":"))
    h2, m2 = map(int, lever.split(":"))
    minutes = (h2 * 60 + m2) - (h1 * 60 + m1)
    if minutes <= 0:
        minutes += 24 * 60
    if jour is None:
        return minutes
    reveil = dt.datetime.combine(jour, dt.time(h2, m2))
    return round(secondes_reelles(reveil - dt.timedelta(minutes=minutes), reveil) / 60)


def _entier(valeur, nom: str, mini: int = 0, maxi: int | None = None) -> int | None:
    """Entier facultatif dans des bornes ; accepte « 45 » ou « 45,0 ».

    Refuse les valeurs hors bornes au lieu de les tronquer : une saisie erronée ne doit pas
    écraser silencieusement une valeur juste.
    """
    if valeur is None or str(valeur).strip() == "":
        return None
    try:
        n = int(float(str(valeur).replace(",", ".")))
    except (ValueError, OverflowError) as exc:
        raise SaisieInvalide(f"{nom} : nombre attendu, reçu {valeur!r}") from exc
    if n < mini or (maxi is not None and n > maxi):
        borne = f"entre {mini} et {maxi}" if maxi is not None else f"≥ {mini}"
        raise SaisieInvalide(f"{nom} doit être {borne}")
    return n


def _reel(valeur, nom: str) -> float | None:
    """Nombre décimal facultatif (virgule ou point), arrondi au dixième.

    Garde-fou de plausibilité 20–400 : pensé pour le poids en kg (« 724 » au lieu de « 72,4 »).
    """
    if valeur is None or str(valeur).strip() == "":
        return None
    try:
        x = float(str(valeur).replace(",", "."))
    except ValueError as exc:
        raise SaisieInvalide(f"{nom} : nombre attendu, reçu {valeur!r}") from exc
    if not 20 <= x <= 400:
        raise SaisieInvalide(f"{nom} : valeur peu plausible ({x})")
    return round(x, 1)


def _texte(valeur) -> str | None:
    """Texte facultatif, espaces retirés ; une chaîne vide devient None (champ « non rempli »)."""
    return str(valeur).strip() or None if valeur is not None else None


def normaliser(saisie: dict) -> dict:
    """Valide une saisie brute (formulaire ou terminal).

    Le sommeil n'est pas calculé ici : il dépend du coucher de la veille (voir `enregistrer`).
    """
    coucher = parse_heure(saisie.get("coucher"))
    lever = parse_heure(saisie.get("lever"))
    return {
        "travail_redige": _texte(saisie.get("travail_redige")),
        "notions": _texte(saisie.get("notions")),
        "focus_min": _entier(saisie.get("focus_min"), "Temps de concentration", 0, 1440),
        "poids_kg": _reel(saisie.get("poids_kg"), "Poids"),
        "nlh_avancement": _texte(saisie.get("nlh_avancement")),
        "nlh_pct": _entier(saisie.get("nlh_pct"), "Avancement NLH", 0, 100),
        "coucher": coucher,
        "lever": lever,
        "ecran_min": _entier(saisie.get("ecran_min"), "Temps d'écran", 0, 1440),
        "sans_sport": 1 if saisie.get("sans_sport") else 0,  # « pas de sport aujourd'hui »
    }


def normaliser_seances(liste: list[dict] | None) -> list[dict]:
    """Valide les séances du jour ; une ligne sans catégorie ni durée est ignorée."""
    out = []
    for brut in liste or []:
        categorie = _texte(brut.get("categorie"))
        duree = _entier(brut.get("duree_min"), "Durée de la séance", 0, 600)
        notes = _texte(brut.get("notes"))
        if categorie is None and not duree and notes is None:
            continue
        if categorie not in CATEGORIES_SPORT:
            raise SaisieInvalide(
                f"Catégorie de séance inconnue : {categorie!r} ({', '.join(CATEGORIES_SPORT)})"
            )
        out.append({"categorie": categorie, "duree_min": duree, "notes": notes})
    return out


def date_valide(valeur: str | dt.date) -> str:
    """Date `AAAA-MM-JJ` (texte ou date) normalisée ; `SaisieInvalide` sinon."""
    if isinstance(valeur, dt.date):
        return valeur.isoformat()
    try:
        return dt.date.fromisoformat(str(valeur).strip()).isoformat()
    except ValueError as exc:
        raise SaisieInvalide(f"Date invalide : {valeur!r} (format AAAA-MM-JJ)") from exc


def enregistrer(date_entry: str | dt.date, saisie: dict, seances: list[dict] | None = None) -> dict:
    """Crée ou met à jour le jour ; `seances` (si fourni) remplace les séances du jour."""
    jour = date_valide(date_entry)
    valeurs = normaliser(saisie)
    liste = normaliser_seances(seances) if seances is not None else None
    if liste:  # une séance enregistrée : ce n'est plus un jour sans sport
        valeurs["sans_sport"] = 0
    with db_session() as conn:
        repo.enregistrer(conn, jour, valeurs)
        if liste is not None:
            repo.remplacer_seances(conn, jour, liste)
        sommeil = _recalculer_sommeil(conn, jour)
        lendemain = (dt.date.fromisoformat(jour) + dt.timedelta(days=1)).isoformat()
        _recalculer_sommeil(conn, lendemain)
    return {**valeurs, "sommeil_min": sommeil, "seances": liste}


def _recalculer_sommeil(conn, jour: str) -> int | None:
    """Sommeil de la nuit qui finit le matin de `jour` : coucher de la veille → lever du jour.

    Ne crée pas de ligne : un jour sans entrée n'a pas de lever, donc pas de sommeil.
    Une nuit sans aucune heure (ni coucher la veille, ni lever) garde sa durée : c'est une
    durée saisie après coup (`saisir_sommeil`), qu'un enregistrement du journal ne doit pas effacer.
    """
    veille = (dt.date.fromisoformat(jour) - dt.timedelta(days=1)).isoformat()
    entree, avant = repo.lire(conn, jour), repo.lire(conn, veille)
    if entree is None:
        return None
    coucher = avant["coucher"] if avant else None
    if coucher is None and entree["lever"] is None:
        return entree["sommeil_min"]
    sommeil = duree_sommeil(coucher, entree["lever"], dt.date.fromisoformat(jour))
    repo.maj_sommeil(conn, jour, sommeil)
    return sommeil


def saisir_sommeil(date_entry: str | dt.date, minutes) -> None:
    """Durée d'une nuit passée, saisie à la main (rangée sur le jour du réveil) ; None l'efface.

    Pour les nuits sans heures de coucher et de lever : la durée saisie reste tant que ces heures
    manquent (voir `_recalculer_sommeil`). Les autres champs du jour ne sont pas touchés.
    """
    jour = date_valide(date_entry)
    valeur = _entier(minutes, "Sommeil (minutes)", 30, 1200)
    with db_session() as conn:
        repo.ecrire_colonne(conn, jour, "sommeil_min", valeur)


def saisir_poids(date_entry: str | dt.date, poids) -> None:
    """Pesée d'un jour quelconque (None l'efface) ; les autres champs du jour ne sont pas touchés."""
    jour = date_valide(date_entry)
    valeur = _reel(poids, "Poids")
    with db_session() as conn:
        repo.ecrire_colonne(conn, jour, "poids_kg", valeur)


def pesees() -> list[dict]:
    """Toutes les pesées enregistrées (date, kg), de la plus récente à la plus ancienne."""
    with db_session() as conn:
        return repo.pesees(conn)


def lire(date_entry: str | dt.date) -> dict | None:
    """Entrée du jour avec ses séances, ou None si rien n'a été saisi ce jour-là."""
    jour = date_valide(date_entry)
    with db_session() as conn:
        entree = repo.lire(conn, jour)
        if entree is not None:
            entree["seances"] = repo.seances(conn, jour)
        return entree


def supprimer(date_entry: str | dt.date) -> None:
    """Supprime l'entrée d'un jour (utilisé par la commande terminal)."""
    with db_session() as conn:
        repo.supprimer(conn, date_valide(date_entry))


def historique(jours: int | None = None, aujourd_hui: dt.date | None = None) -> list[dict]:
    """Entrées des `jours` derniers jours (toutes si None), chacune avec ses séances.

    Les séances sont lues en une requête puis regroupées par jour, pour éviter une requête
    par jour (N+1).
    """
    depuis = None
    if jours:
        depuis = ((aujourd_hui or dt.date.today()) - dt.timedelta(days=jours - 1)).isoformat()
    with db_session() as conn:
        entrees = repo.historique(conn, depuis)
        toutes = repo.seances_depuis(conn, depuis)
    par_jour: dict[str, list[dict]] = {}
    for seance in toutes:
        par_jour.setdefault(seance["date_entry"], []).append(seance)
    for e in entrees:
        e["seances"] = par_jour.get(e["date_entry"], [])
    return entrees


def resume(entrees: list[dict]) -> dict:
    """Totaux et moyennes sur une liste d'entrées (ex. les 7 derniers jours)."""

    def vals(col):
        """Valeurs non nulles d'une colonne sur les entrées."""
        return [e[col] for e in entrees if e.get(col) is not None]

    seances = [s for e in entrees for s in e.get("seances", [])]
    sport = [s for s in seances if s["categorie"] != KINE]
    par_categorie: dict[str, int] = {}
    for s in seances:
        par_categorie[s["categorie"]] = par_categorie.get(s["categorie"], 0) + (s["duree_min"] or 0)
    poids = sorted(
        (e["date_entry"], e["poids_kg"]) for e in entrees if e.get("poids_kg") is not None
    )
    return {
        "jours_saisis": len(entrees),
        "sport_min": sum(s["duree_min"] or 0 for s in sport),
        "seances": len(sport),
        "kine": sum(1 for s in seances if s["categorie"] == KINE),
        "par_categorie": par_categorie,
        "focus_min": sum(vals("focus_min")),
        "sommeil_moy_min": round(mean(vals("sommeil_min"))) if vals("sommeil_min") else None,
        "poids_dernier": poids[-1][1] if poids else None,
        "poids_variation": round(poids[-1][1] - poids[0][1], 1) if len(poids) > 1 else None,
        "nlh_pct": next((e["nlh_pct"] for e in entrees if e.get("nlh_pct") is not None), None),
        "notions": sum(1 for e in entrees if e.get("notions")),
    }
