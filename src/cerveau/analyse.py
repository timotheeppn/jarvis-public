"""Analyse de la note du jour, sans IA et sans base : fonctions pures, testables seules.

Entrée : le texte brut de la note et une date de référence (le jour de la note).
Sortie : des blocs (texte + empreinte sha256) et, pour chacun, des propositions typées.

Syntaxe reconnue (antisèche complète : docs/cerveau.md) :

- cases : `- [ ]` tâche ouverte, `- [x]` tâche faite, `- [-]` annulée (ignorée) ;
- préfixes : `À faire:` / `TODO:` / `Tâche:`, `Devoir:`, `Examen:`, `Décision:`, `Idée:`, `Appris:` (casse et accents
  indifférents) ; une ligne qui finit par « : » suivie d'une liste donne son type et ses
  étiquettes à chaque élément de la liste ;
- axes `@etudes @aviation @corps @perso`, projet `+NLH`, objectif `#permis`, durée `~2h`, `90m`, `1h30`, `(45 min)`,
  priorité `!!!` (1), `!!` (2), `!3`, `!4` ;
- dates en français, relatives à la date de référence : aujourd'hui, demain, après-demain,
  lundi…dimanche (le prochain, jamais le jour même), « lundi prochain » (celui de la semaine
  suivante), « dans 3 jours / 2 semaines », « avant vendredi », « le 12/01 », « 12 janvier »,
  2026-12-12.

- créneaux (règles de Jarvis, `regles.py`) : une ligne faite seulement de créneaux à heure fixe
  (« cours de AI05 de 8 à 11h puis kiné à 11h ») donne un rendez-vous par créneau.

Tout le texte qui ne porte aucune de ces marques forme, par bloc, une proposition « inconnu » :
c'est le travail de l'IA à l'étape 2.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import unicodedata
from dataclasses import dataclass, replace

from src.cerveau import regles

TYPES = ("tache", "rdv", "decision", "idee", "appris", "inconnu")
AXES = ("etudes", "aviation", "corps", "perso")


@dataclass(frozen=True)
class Proposition:
    type: str
    titre: str
    axe: str | None = None
    projet: str | None = None
    echeance: str | None = None  # AAAA-MM-JJ
    duree_min: int | None = None
    priorite: int | None = None  # 1 (urgent) à 4
    fait: bool = False
    genre: str | None = None  # « devoir » ou « examen » (préfixes Devoir: / Examen:)
    objectif: str | None = None  # mot écrit après « # » : objectif à retrouver par son titre
    heure: str | None = None  # HH:MM, rendez-vous
    heure_fin: str | None = None  # HH:MM


@dataclass(frozen=True)
class Bloc:
    ordre: int
    texte: str
    empreinte: str
    propositions: tuple[Proposition, ...]

    @property
    def en_attente(self) -> bool:
        """Un bloc reste « en attente » tant qu'une partie n'a pas été comprise (type inconnu)."""
        return any(p.type == "inconnu" for p in self.propositions)


def sans_accents(texte: str) -> str:
    """Minuscules sans accents : « Décision » → « decision »."""
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn").lower()


def empreinte(texte: str) -> str:
    """sha256 du bloc, espaces de fin de ligne ignorés (un espace en trop ne crée pas de doublon)."""
    propre = "\n".join(ligne.rstrip() for ligne in texte.strip().splitlines())
    return hashlib.sha256(propre.encode("utf-8")).hexdigest()


# ── Découpage en blocs ─────────────────────────────────────────────────────────

_PUCE = re.compile(r"^\s*(?:[-*•]|\+(?=\s)|\d{1,2}[.)])\s+")
_CASE = re.compile(r"^\[([ xX-])\]\s*")
_TITRE_MD = re.compile(r"^#{1,6}\s")


def _est_element(ligne: str) -> bool:
    return bool(_PUCE.match(ligne) or _CASE.match(ligne.lstrip()))


def decouper(texte: str) -> list[str]:
    """Découpe la note en blocs.

    - une ligne vide sépare deux blocs ;
    - les éléments de liste qui se suivent forment un bloc ;
    - un paragraphe et une liste qui se touchent sont deux blocs, sauf si la dernière ligne du
      paragraphe finit par « : » (elle introduit la liste) ;
    - un titre Markdown (`# …`) est un bloc à lui seul.
    """
    blocs: list[str] = []
    courant: list[str] = []
    mode: str | None = None

    def clore() -> None:
        nonlocal courant, mode
        if courant:
            blocs.append("\n".join(courant))
        courant, mode = [], None

    for brute in texte.replace("\r\n", "\n").split("\n"):
        ligne = brute.rstrip()
        if not ligne.strip():
            clore()
            continue
        if _TITRE_MD.match(ligne):
            clore()
            blocs.append(ligne)
            continue
        if _est_element(ligne) or (mode == "liste" and ligne[:1].isspace()):
            genre = "liste"  # un élément, ou la suite indentée de l'élément précédent
        else:
            genre = "para"
        if courant and genre != mode:
            introduit = mode == "para" and genre == "liste" and courant[-1].endswith(":")
            if not introduit:
                clore()
        courant.append(ligne)
        mode = genre
    clore()
    return blocs


# ── Dates ──────────────────────────────────────────────────────────────────────

_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS = {
    "janvier": 1,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
}
_MOIS_RE = (
    r"janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre"
)
_JOURS_RE = "|".join(_JOURS)
_APOS = "['’]"
# Mot de liaison avalé avec la date : « avant vendredi », « pour demain », « d'ici lundi ».
_LIAISON = rf"(?:(?:avant|pour|d{_APOS}ici|au plus tard|jusqu{_APOS}(?:au|à|a)|le)\s+)?"
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}

_DATES = [
    ("iso", re.compile(rf"{_LIAISON}\b(\d{{4}})-(\d{{2}})-(\d{{2}})\b", re.I)),
    (
        "numerique",
        re.compile(
            rf"{_LIAISON}(?:(?:{_JOURS_RE})\s+)?\b(\d{{1,2}})/(\d{{1,2}})(?:/(\d{{2}}|\d{{4}}))?\b",
            re.I,
        ),
    ),
    (
        "mois",
        re.compile(
            rf"{_LIAISON}(?:(?:{_JOURS_RE})\s+)?\b(1er|\d{{1,2}})\s+({_MOIS_RE})(?:\s+(\d{{4}}))?\b",
            re.I,
        ),
    ),
    (
        "dans",
        re.compile(
            r"\bdans\s+(\d{1,3}|un|une|deux|trois|quatre|cinq|six)\s+(jours?|semaines?)\b", re.I
        ),
    ),
    ("apres_demain", re.compile(rf"{_LIAISON}\bapr[eè]s[- ]demain\b", re.I)),
    ("demain", re.compile(rf"{_LIAISON}\bdemain\b", re.I)),
    ("aujourdhui", re.compile(rf"{_LIAISON}\baujourd{_APOS}?hui\b", re.I)),
    ("jour", re.compile(rf"{_LIAISON}\b({_JOURS_RE})(\s+prochain)?\b", re.I)),
]


def _jour_semaine(nom: str, prochain: bool, ref: dt.date) -> dt.date:
    cible = _JOURS.index(nom.lower())
    if prochain:  # celui de la semaine suivante (semaine du lundi au dimanche)
        lundi_suivant = ref - dt.timedelta(days=ref.weekday()) + dt.timedelta(days=7)
        return lundi_suivant + dt.timedelta(days=cible)
    ecart = (cible - ref.weekday()) % 7 or 7  # jamais le jour même : « aujourd'hui » existe pour ça
    return ref + dt.timedelta(days=ecart)


def _jour_mois(jour: int, mois: int, annee: int | None, ref: dt.date) -> dt.date | None:
    """Date sans année : la prochaine occurrence (aujourd'hui compris)."""
    try:
        if annee is not None:
            return dt.date(annee + 2000 if annee < 100 else annee, mois, jour)
    except ValueError:
        return None
    for a in range(
        ref.year, ref.year + 9
    ):  # 29 février : l'année bissextile suivante (8 ans au plus)
        try:
            date = dt.date(a, mois, jour)
        except ValueError:  # 31/02 : jamais ; 29/02 : pas cette année
            continue
        if date >= ref:
            return date
    return None


def _date_de(genre: str, m: re.Match, ref: dt.date) -> dt.date | None:
    if genre == "iso":
        try:
            return dt.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    if genre == "numerique":
        return _jour_mois(int(m[1]), int(m[2]), int(m[3]) if m[3] else None, ref)
    if genre == "mois":
        jour = 1 if m[1].lower() == "1er" else int(m[1])
        return _jour_mois(jour, _MOIS[sans_accents(m[2])], int(m[3]) if m[3] else None, ref)
    if genre == "dans":
        n = int(m[1]) if m[1].isdigit() else _NOMBRES[m[1].lower()]
        return ref + dt.timedelta(days=n * (7 if m[2].lower().startswith("semaine") else 1))
    if genre == "apres_demain":
        return ref + dt.timedelta(days=2)
    if genre == "demain":
        return ref + dt.timedelta(days=1)
    if genre == "aujourdhui":
        return ref
    return _jour_semaine(m[1], bool(m[2]), ref)


def trouver_date(texte: str, ref: dt.date) -> tuple[int, int, dt.date] | None:
    """Première date reconnue (dans l'ordre des motifs, du plus précis au plus vague) :
    (début, fin, date), le passage couvrant aussi le mot de liaison (« pour demain »)."""
    for genre, motif in _DATES:
        for m in motif.finditer(texte):
            date = _date_de(genre, m, ref)
            if date is not None:
                return m.start(), m.end(), date
    return None


def extraire_date(texte: str, ref: dt.date) -> tuple[str, dt.date | None]:
    """Première date reconnue, retirée du texte."""
    trouvee = trouver_date(texte, ref)
    if trouvee is None:
        return texte, None
    debut, fin, date = trouvee
    return texte[:debut] + " " + texte[fin:], date


# ── Durée, priorité, axe, projet ───────────────────────────────────────────────

_DUREES = [
    # ~2h, ~1h30, ~45m, ~45 min
    re.compile(r"~\s*(?:(\d{1,2})\s*h\s*(\d{1,2})?|(\d{1,3})\s*(?:minutes?|min|mn|m)\b)", re.I),
    # (45 min), (2h), (1h30)
    re.compile(r"\(\s*(?:(\d{1,2})\s*h\s*(\d{1,2})?|(\d{1,3})\s*(?:minutes?|min|mn|m))\s*\)", re.I),
    # 1h30 (pas une heure de rendez-vous : « à 14h30 » est laissé tel quel)
    re.compile(r"(?<![\w:])(\d{1,2})h(\d{2})\b()", re.I),
    # 90m, 90 min, 45mn
    re.compile(r"(?<![\w~])()()(\d{1,3})(?:m|\s?min(?:utes?)?|\s?mn)\b", re.I),
]
_HEURE_RDV = re.compile(r"(?:\b(?:à|a|vers|dès|des|rdv)\s*)$", re.I)


def extraire_duree(texte: str) -> tuple[str, int | None]:
    for motif in _DUREES:
        for m in motif.finditer(texte):
            if _HEURE_RDV.search(texte[: m.start()]):
                continue
            heures, minutes, seules = m.group(1), m.group(2), m.group(3)
            duree = int(seules) if seules else int(heures or 0) * 60 + int(minutes or 0)
            if duree > 0:
                return texte[: m.start()] + " " + texte[m.end() :], duree
    return texte, None


_PRIORITE = re.compile(r"(?<!\S)(!!!|!!|![1-4])(?!\S)")
_AXE = re.compile(r"(?<!\S)@(etudes|études|aviation|corps|perso)\b", re.I)
_PROJET = re.compile(r"(?<!\S)\+([^\W\d_][\w-]*)")
# « #permis » : objectif. Une lettre juste après « # » (un titre Markdown « # Titre » a une espace).
_OBJECTIF = re.compile(r"(?<!\S)#([^\W\d_][\w-]*)")


def extraire(texte: str, ref: dt.date) -> tuple[str, dict]:
    """Retire du texte les marques reconnues ; renvoie le texte restant et les valeurs trouvées."""
    meta: dict = {}
    texte, date = extraire_date(texte, ref)
    if date:
        meta["echeance"] = date.isoformat()
    texte, duree = extraire_duree(texte)
    if duree:
        meta["duree_min"] = duree
    if m := _PRIORITE.search(texte):
        marque = m[1]
        meta["priorite"] = {"!!!": 1, "!!": 2}.get(marque) or int(marque[1])
        texte = _PRIORITE.sub(" ", texte)
    if m := _AXE.search(texte):
        meta["axe"] = sans_accents(m[1])
        texte = _AXE.sub(" ", texte)
    if m := _PROJET.search(texte):
        meta["projet"] = m[1].lower()
        texte = _PROJET.sub(" ", texte)
    if m := _OBJECTIF.search(texte):
        meta["objectif"] = m[1]
        texte = _OBJECTIF.sub(" ", texte)
    return _nettoyer(texte), meta


def _nettoyer(texte: str) -> str:
    texte = re.sub(r"\s{2,}", " ", texte).strip()
    texte = re.sub(r"\(\s*\)", "", texte)
    return texte.strip(" \t-–—,;:").strip()


# ── Analyse d'un bloc ──────────────────────────────────────────────────────────

_PREFIXE = re.compile(
    r"^(?P<mot>[àa]\s*faire|todo|t[âa]che|d[ée]cision|id[ée]e|appris|devoirs?|examens?)\s*:\s*",
    re.I,
)
_TYPE_PREFIXE = {
    "afaire": "tache",
    "todo": "tache",
    "tache": "tache",
    "decision": "decision",
    "idee": "idee",
    "appris": "appris",
    # Devoir et examen : des tâches d'études, rangées sur la page École (voir analyser_bloc).
    "devoir": "devoir",
    "devoirs": "devoir",
    "examen": "examen",
    "examens": "examen",
}


# « rdv dentiste jeudi 14h », « Rendez-vous : … » : deux-points facultatifs.
_RDV = re.compile(r"^(?:rdv|rendez[- ]vous)\b\s*:?\s*", re.I)
_H = r"([01]?\d|2[0-3])\s?(?:h|:)\s?([0-5]\d)?"
_HEURES = re.compile(
    rf"(?:\bde\s+|\b(?:à|a|vers|dès|des)\s+)?(?<![\w:]){_H}(?:\s*(?:-|–|à|a|jusqu'à)\s*{_H})?(?![\w:])",
    re.I,
)


def extraire_heure(texte: str) -> tuple[str, dict]:
    """Heure d'un rendez-vous (« 14h », « à 9h30 », « 14:00-15h30 », « de 10h à 12h »), retirée."""
    m = _HEURES.search(texte)
    if not m:
        return texte, {}
    heures = {"heure": f"{int(m[1]):02d}:{m[2] or '00'}"}
    if m[3]:
        heures["heure_fin"] = f"{int(m[3]):02d}:{m[4] or '00'}"
    return texte[: m.start()] + " " + texte[m.end() :], heures


def _prefixe(texte: str) -> tuple[str | None, str]:
    if m := _RDV.match(texte):
        return "rdv", texte[m.end() :]
    m = _PREFIXE.match(texte)
    if not m:
        return None, texte
    mot = sans_accents(re.sub(r"\s+", "", m["mot"]))
    return _TYPE_PREFIXE[mot], texte[m.end() :]


def analyser_bloc(texte: str, ref: dt.date, defaut: dt.date | None = None) -> list[Proposition]:
    """Propositions d'un bloc : une par ligne typée (case, préfixe, élément d'une liste introduite
    par un type, ligne faite de créneaux), plus une « inconnu » qui regroupe tout le reste du bloc.

    `ref` : référence des dates relatives ; `defaut` : jour d'un rendez-vous sans date (le jour
    de la note ; différent de `ref` la nuit, voir regles.R-NUIT)."""
    defaut = defaut or ref
    lignes = texte.split("\n")
    if len(lignes) == 1 and _TITRE_MD.match(lignes[0]):
        return []  # un titre range la note, il ne propose rien
    propositions: list[Proposition] = []
    libres: list[str] = []
    meta_libre: dict = {}
    contexte: dict = {}
    type_contexte: str | None = None

    precedente: int | None = None  # proposition de la ligne précédente (pour une suite indentée)
    for i, ligne in enumerate(lignes):
        puce = _PUCE.match(ligne)
        if (
            not puce
            and ligne[:1].isspace()
            and precedente is not None
            and not _CASE.match(ligne.lstrip())
        ):
            suite, _ = extraire(ligne, ref)
            p = propositions[precedente]
            propositions[precedente] = replace(p, titre=f"{p.titre} {suite}".strip())
            continue
        precedente = None
        contenu = ligne[puce.end() :] if puce else ligne.strip()
        case = _CASE.match(contenu)
        if case:
            contenu = contenu[case.end() :]
        type_ligne, contenu = _prefixe(contenu)
        heures: dict = {}
        if type_ligne == "rdv" or (puce and not case and not type_ligne and type_contexte == "rdv"):
            contenu, heures = extraire_heure(contenu)
        reste, meta = extraire(contenu, ref)
        if heures:
            meta.update(heures)

        suivante_est_liste = i + 1 < len(lignes) and _est_element(lignes[i + 1])
        if not puce and not case and ligne.endswith(":") and suivante_est_liste:
            # « À faire @perso : » + liste : le type peut suivre les étiquettes
            contexte, type_contexte = meta, type_ligne or _prefixe(reste + ":")[0]
            continue
        if case and case[1] == "-":
            continue  # tâche annulée dans la note : rien à proposer
        valeurs = {**contexte, **meta}
        if case:
            type_final = "tache"
        else:
            type_final = type_ligne or (type_contexte if puce else None)
        if type_final is None and (trouves := regles.creneaux(contenu)):
            # R-CRENEAU : « cours de AI05 de 8 à 11h puis kiné à 11h » → deux rendez-vous
            jour = valeurs.get("echeance") or defaut.isoformat()
            for c in trouves:
                propositions.append(
                    Proposition(
                        type="rdv",
                        titre=c.titre,
                        echeance=jour,
                        heure=c.heure,
                        heure_fin=c.heure_fin,
                    )
                )
            continue
        if type_final is None:
            if reste:
                libres.append(reste)
                meta_libre = {**valeurs, **meta_libre}  # la première marque trouvée l'emporte
            continue
        if not reste:
            continue
        if type_final in ("devoir", "examen"):
            valeurs = {"axe": "etudes", **valeurs, "genre": type_final}
            type_final = "tache"
        elif case and type_contexte in ("devoir", "examen"):
            valeurs = {"axe": "etudes", **valeurs, "genre": type_contexte}
        if type_final == "rdv":  # sans date : le jour de la note
            valeurs = {"echeance": defaut.isoformat(), **valeurs}
            if reste.lower().startswith(
                ("avec ", "chez ")
            ):  # « rdv avec Paul » → « Rdv avec Paul »
                reste = f"Rdv {reste}"
        precedente = len(propositions)
        propositions.append(
            Proposition(
                type=type_final,
                titre=reste,
                fait=bool(case and case[1] in "xX"),
                **valeurs,
            )
        )

    if libres:
        propositions.append(Proposition(type="inconnu", titre="\n".join(libres), **meta_libre))
    return propositions


def analyser(texte: str, ref: dt.date, defaut: dt.date | None = None) -> list[Bloc]:
    """Note complète → blocs ordonnés, avec leur empreinte et leurs propositions."""
    return [
        Bloc(
            ordre=i,
            texte=b,
            empreinte=empreinte(b),
            propositions=tuple(analyser_bloc(b, ref, defaut)),
        )
        for i, b in enumerate(decouper(texte))
    ]
