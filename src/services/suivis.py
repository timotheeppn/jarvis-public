"""Suivis libres : des champs que Tim crée lui-même (« suis mon nombre de cafés par jour »), dans
la discussion ou la page Journal, sans toucher au code.

Un suivi a un nom, un genre et au plus une valeur par jour :
- `nombre` : avec une unité facultative (« 3 tasses ») ;
- `duree` : gardée en minutes (« 1h30 », « 45 min ») ;
- `oui_non` : 1 ou 0 ;
- `texte` : quelques mots.

Une nouvelle valeur le même jour remplace l'ancienne. Arrêter un suivi le cache sans rien effacer ;
le recréer avec le même nom le fait revenir avec son historique.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3

from src.cerveau.analyse import sans_accents
from src.repositories import suivis as depot

GENRES = {"nombre": "nombre", "duree": "durée", "oui_non": "oui/non", "texte": "texte"}
NOM_MAX = 60
UNITE_MAX = 20
TEXTE_MAX = 500
SUIVIS_MAX = 30  # au-delà, la page Journal et la consigne de Claude deviennent illisibles
_OUI = {"oui", "o", "1", "vrai", "fait"}
_NON = {"non", "n", "0", "faux", "pas fait"}


class SuiviInvalide(ValueError):
    """Saisie refusée ; le message est montré tel quel."""


class SuiviIntrouvable(SuiviInvalide):
    pass


def _propre(texte: object) -> str:
    return re.sub(r"\s+", " ", str(texte or "")).strip()


def creer(
    conn: sqlite3.Connection, nom: str, genre: str, unite: str | None, jour: dt.date
) -> tuple[dict, str | None]:
    """Crée le suivi, ou relance celui du même nom s'il était arrêté. Renvoie le suivi et ce qui
    a été fait : « créé », « repris », ou None s'il est déjà en cours."""
    nom, unite = _propre(nom), _propre(unite)
    if not nom:
        raise SuiviInvalide("Donne un nom au suivi.")
    if len(nom) > NOM_MAX:
        raise SuiviInvalide(f"Nom trop long ({NOM_MAX} caractères au plus).")
    if genre not in GENRES:
        raise SuiviInvalide("Genre inconnu (nombre, durée, oui/non ou texte).")
    if len(unite) > UNITE_MAX:
        raise SuiviInvalide(f"Unité trop longue ({UNITE_MAX} caractères au plus).")
    cle = sans_accents(nom)
    existant = depot.par_cle(conn, cle)
    if existant and existant["genre"] != genre:
        raise SuiviInvalide(
            f"« {existant['nom']} » existe déjà, en {GENRES[existant['genre']]} : "
            "choisis un autre nom."
        )
    if existant and not existant["archive"]:
        return existant, None
    if len(depot.liste(conn)) >= SUIVIS_MAX:
        raise SuiviInvalide(f"{SUIVIS_MAX} suivis au plus : arrêtes-en un d'abord.")
    if existant:
        depot.archiver(conn, existant["id"], False)
        return {**existant, "archive": 0}, "repris"
    cree = depot.creer(
        conn, nom, cle, genre, unite if genre == "nombre" and unite else None, jour.isoformat()
    )
    return depot.par_cle(conn, cle), "créé" if cree else None


def trouver(conn: sqlite3.Connection, suivi_id: int | None, nom: str = "") -> dict:
    """Suivi en cours, par son id ou son nom (casse et accents indifférents)."""
    s = depot.lire(conn, suivi_id) if suivi_id else depot.par_cle(conn, sans_accents(_propre(nom)))
    if s is None or s["archive"]:
        raise SuiviIntrouvable("Suivi introuvable.")
    return s


def arreter(conn: sqlite3.Connection, suivi_id: int) -> dict:
    s = trouver(conn, suivi_id)
    depot.archiver(conn, s["id"], True)
    return s


def lire_valeur(suivi: dict, brut: object) -> tuple[float | None, str | None]:
    """Ce qui est saisi ou renvoyé par Claude → (valeur, texte). Vide : (None, None)."""
    v = _propre(brut)
    if not v:
        return None, None
    genre, nom = suivi["genre"], suivi["nom"]
    if genre == "texte":
        if len(v) > TEXTE_MAX:
            raise SuiviInvalide(f"{nom} : {TEXTE_MAX} caractères au plus.")
        return None, v
    v = v.lower()
    if genre == "oui_non":
        if v in _OUI | _NON:
            return float(v in _OUI), None
        raise SuiviInvalide(f"{nom} : oui ou non attendu.")
    if genre == "duree":
        m = re.fullmatch(r"(?:(\d{1,2}) ?h(?: ?(\d{1,2}))?|(\d{1,4}))(?: ?(?:min|mn|m))?", v)
        minutes = (int(m[3]) if m[3] else int(m[1]) * 60 + int(m[2] or 0)) if m else -1
        if not 0 <= minutes <= 1440:
            raise SuiviInvalide(f"{nom} : durée attendue (ex. 45 ou 1h30).")
        return float(minutes), None
    # « 3 tasses », « 1 tasse » : l'unité recopiée ne gêne pas
    if suivi["unite"] and (m := re.fullmatch(r"(.*\d) ?(\D+)", v)):
        if m[2][:3] == suivi["unite"].lower()[:3]:
            v = m[1]
    m = re.fullmatch(r"-?\d{1,9}(?:\.\d{1,3})?", v.replace(" ", "").replace(",", "."))
    if not m:
        raise SuiviInvalide(f"{nom} : nombre attendu (ex. 3 ou 2,5).")
    return float(m[0]), None


def noter(conn: sqlite3.Connection, suivi_id: int, date: dt.date, brut: object) -> tuple[str, bool]:
    """Écrit la valeur du jour (vide : l'efface). Renvoie la valeur en clair et si elle a changé."""
    s = trouver(conn, suivi_id)
    valeur, texte = lire_valeur(s, brut)
    change = depot.valeur(conn, s["id"], date.isoformat()) != (valeur, texte)
    if change:
        depot.ecrire(conn, s["id"], date.isoformat(), valeur, texte)
    return en_clair({**s, "valeur": valeur, "texte": texte}), change


def en_clair(v: dict) -> str:
    """« 3 tasses », « 1 h 30 », « oui » ; "" sans valeur. `v` : genre, unite, valeur, texte."""
    if v["texte"] is not None:
        return v["texte"]
    if v["valeur"] is None:
        return ""
    if v["genre"] == "oui_non":
        return "oui" if v["valeur"] else "non"
    if v["genre"] == "duree":
        h, m = divmod(int(v["valeur"]), 60)
        return f"{h} h {m:02d}" if h else f"{m} min"
    nombre = f"{v['valeur']:.3f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{nombre} {v['unite']}" if v["unite"] else nombre


def etat(conn: sqlite3.Connection, date: dt.date) -> dict:
    """Suivis en cours avec leur valeur de ce jour-là (page Journal)."""
    jour = date.isoformat()
    du_jour = {v["suivi_id"]: v for v in depot.valeurs(conn, jour, jour)}
    return {
        "date": jour,
        "suivis": [
            {
                **{c: s[c] for c in ("id", "nom", "genre", "unite")},
                "saisie": en_clair({**du_jour[s["id"]], "unite": None})
                if s["id"] in du_jour
                else "",
            }
            for s in depot.liste(conn)
        ],
    }


def series(conn: sqlite3.Connection, fin: dt.date, jours: int) -> list[dict]:
    """Un suivi en cours par élément, avec un point par jour (page Bilan)."""
    dates = [(fin - dt.timedelta(days=jours - 1 - i)).isoformat() for i in range(jours)]
    lues = {(v["suivi_id"], v["date"]): v for v in depot.valeurs(conn, dates[0], dates[-1])}
    vide = {"valeur": None, "texte": None}
    return [
        {
            **{c: s[c] for c in ("id", "nom", "genre", "unite")},
            "serie": [
                {"date": d, **{c: lues.get((s["id"], d), vide)[c] for c in vide}} for d in dates
            ],
        }
        for s in depot.liste(conn)
    ]


def par_jour(conn: sqlite3.Connection, debut: str, fin: str) -> dict[str, str]:
    """« Cafés : 3 tasses ; Méditation : oui » par jour, pour Claude (discussion et résumé)."""
    jours: dict[str, list[str]] = {}
    for v in depot.valeurs(conn, debut, fin):
        jours.setdefault(v["date"], []).append(f"{v['nom']} : {en_clair(v)}")
    return {d: " ; ".join(t) for d, t in jours.items()}


def pour_claude(conn: sqlite3.Connection, jour: dt.date) -> list[str]:
    """Suivis en cours avec leur #id et leur valeur d'aujourd'hui, pour la discussion."""
    lignes = []
    du_jour = {
        v["suivi_id"]: en_clair(v) for v in depot.valeurs(conn, jour.isoformat(), jour.isoformat())
    }
    for s in depot.liste(conn):
        unite = f", en {s['unite']}" if s["unite"] else ""
        lignes.append(
            f"- #{s['id']} {s['nom']} ({s['genre']}{unite}) : "
            f"aujourd'hui {du_jour.get(s['id'], 'rien de noté')}"
        )
    return ["Suivis libres (#id pour y noter une valeur) :", *lignes] if lignes else []
