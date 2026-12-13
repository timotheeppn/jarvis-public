"""Savoirs : les fichiers de cours de Tim, rangés, cherchables et reliés entre eux.

- **Lecture seule** des dossiers listés dans `JARVIS_SAVOIRS_DOSSIERS` (secrets.env, séparés par
  « : »). Jarvis n'écrit, ne déplace ni ne supprime jamais rien dans ces dossiers.
- **Index** dans la base (`savoirs_fichiers`) : chemin, dossier, période et matière déduites de
  l'arborescence (`classer`), type, taille, date, et le texte extrait (`extraire_texte`) pour la
  recherche plein texte (SQLite FTS5, `savoirs_recherche`).
- **Réindexation incrémentale** (`indexer`) : seuls les fichiers nouveaux ou modifiés (taille ou
  date) sont relus. Chaque nuit (`demarrer`, lanceur seulement) et par le bouton « Actualiser ».
  Le serveur est lent (Celeron) : extraction bornée en taille, en pages et en durée.
- **Reliés** (`fiche`) : même dossier, même matière ailleurs (autre semestre, autre année), et
  fichiers qui partagent les mots-clés du fichier.
- **Demande à Jarvis** lit les meilleurs extraits par `pour_claude` (src/cerveau/question.py).
"""

from __future__ import annotations

import datetime as dt
import html
import logging
import math
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

from src.config import get_secret
from src.core.tz import now_local
from src.database.connection import db_session
from src.repositories import savoirs as repo

log = logging.getLogger(__name__)

TEXTE_MAX = 60_000  # caractères gardés par fichier
LECTURE_MAX = 400_000  # octets lus d'un fichier texte ou d'une partie de document
PDF_TAILLE_MAX = 80 * 1024 * 1024  # au-delà, le PDF est listé sans son texte
PDF_PAGES_MAX = 40
PDF_DELAI_S = 30
APERCU_MAX = 20_000  # caractères d'aperçu envoyés à l'interface
LOT = 25  # fichiers par transaction pendant l'indexation
HEURES_NUIT = range(3, 7)  # la réindexation de la nuit se fait entre 3 h et 7 h

# Dossiers techniques (projets Unity, Node, Python, Git…) et fichiers sans intérêt à lire.
DOSSIERS_IGNORES = {
    "node_modules",
    ".git",
    "library",
    "temp",
    "obj",
    "venv",
    "env",
    "__pycache__",
    "build",
    "builds",
    "logs",
    "dist",
    "jre",
    "jdk",
    "$recycle.bin",
    "system volume information",
}
EXTENSIONS_IGNOREES = {
    "meta",
    "pyc",
    "class",
    "o",
    "so",
    "dll",
    "exe",
    "fasl",
    "sample",
    "tmp",
    "lock",
    "asset",
    "prefab",
    "mat",
    "controller",
    "anim",
    "physicmaterial",
}

GENRES = {
    "pdf": {"pdf"},
    "image": {"png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "heic"},
    "code": set(
        "py c h cpp hpp cs js ts tsx jsx java kt sql sh m r html css php cl lisp rb go rs pas ipynb".split()
    ),
    "texte": {"txt", "md", "csv", "tex", "json", "xml", "yml", "yaml"},
    "document": {"odt", "docx", "doc", "rtf"},
    "presentation": {"pptx", "odp", "ppt"},
    "tableur": {"xlsx", "ods", "xls"},
}
_GENRE_DE = {ext: g for g, exts in GENRES.items() for ext in exts}

# Ouverture dans le navigateur : seulement des types qui ne peuvent pas exécuter de script.
# Tout le reste (HTML, SVG, documents…) part en téléchargement.
_DANS_LE_NAVIGATEUR = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
}

_CODE_UV = re.compile(r"^[A-Za-z]{2}\d{2}$")  # AI38, MT01, GI03…
_MOTS_VIDES = set(
    "alors aussi autre avant avec avoir cette comme dans depuis donc elle elles entre est etait "
    "etre faire leur leurs mais meme nous pour plus quand quel quelle sans selon sont sous tout "
    "tous toute toutes tres une vous votre that this with from have will which their there "
    "page pages figure exercice exercices question questions partie chapitre".split()
)


# Vocabulaire de programmation, écarté des notions de la galaxie (fichiers HTML, JSON, notes de TP).
_MOTS_CODE = set(
    "false true print println printf hello world users style project window frame depth "
    "dependencies return include import public private class static string const function "
    "width height color margin padding border value values index input output scanf malloc "
    "struct typedef define while break void float double".split()
)


class SavoirsInvalide(ValueError):
    pass


# ─── Réglages et fonctions pures ─────────────────────────────────────


def racines() -> list[str]:
    """Dossiers racines réglés (`JARVIS_SAVOIRS_DOSSIERS`), en chemins absolus, sans doublon."""
    vus: list[str] = []
    for brut in get_secret("jarvis", "savoirs_dossiers", "").split(":"):
        if brut.strip():
            chemin = str(Path(brut.strip()).expanduser().resolve())
            if chemin not in vus:
                vus.append(chemin)
    return vus


def sans_accents(texte: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texte) if unicodedata.category(c) != "Mn"
    )


def genre(extension: str) -> str:
    return _GENRE_DE.get(extension, "autre")


def classer(dossier: str) -> tuple[str | None, str | None]:
    """(période, matière) d'un dossier relatif, d'après l'arborescence.

    Parmi les 3 premiers niveaux, le dernier nommé comme une UV (2 lettres + 2 chiffres) est la
    matière, le dossier au-dessus la période : `UTC/GI03/AI38/TD` → (GI03, AI38). Sans code
    d'UV, le 1er niveau est la période et le 2e la matière : `PT/Maths/Cours` → (PT, Maths).
    """
    parties = [p for p in dossier.split("/") if p][:3]
    if not parties:
        return None, None
    codes = [i for i, p in enumerate(parties) if _CODE_UV.match(p)]
    if codes:
        i = codes[-1]
        return (parties[i - 1] if i else None), parties[i].upper()
    if len(parties) == 1:
        return None, parties[0]
    return parties[0], parties[1]


def cle_matiere(matiere: str | None) -> str | None:
    """Clé pour retrouver une matière d'une année à l'autre : le code d'UV tel quel, sinon les
    4 premières lettres sans accents (« Maths » et « Mathématiques » → « math »)."""
    if not matiere:
        return None
    simple = re.sub(r"[^a-z0-9]", "", sans_accents(matiere).lower())
    if not simple:
        return None
    return simple if _CODE_UV.match(matiere) else simple[:4]


def ignore_dossier(nom: str) -> bool:
    return nom.startswith(".") or nom.lower() in DOSSIERS_IGNORES


def ignore_fichier(nom: str) -> bool:
    if nom.startswith((".", "~$")):
        return True
    return Path(nom).suffix.lower().lstrip(".") in EXTENSIONS_IGNOREES


def _propre(texte: str) -> str:
    texte = texte.replace("\x00", "").replace(repo.DEBUT_MARQUE, "").replace(repo.FIN_MARQUE, "")
    texte = re.sub(r"[ \t\f\v]+", " ", texte)
    texte = re.sub(r"\n\s*\n+", "\n\n", texte)
    return texte.strip()[:TEXTE_MAX]


def _decoder(octets: bytes) -> str:
    try:
        return octets.decode("utf-8")
    except UnicodeDecodeError:
        return octets.decode("latin-1")


def _xml_en_texte(xml: str) -> str:
    """Texte d'un XML de document (Word, PowerPoint, OpenDocument) : un paragraphe par ligne."""
    xml = re.sub(r"</(w:p|a:p|text:p|text:h)>|<(w:br|text:line-break)\s*/>", "\n", xml)
    xml = re.sub(r"<(w:tab|text:tab)\s*/>", " ", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def _texte_zip(chemin: Path, extension: str) -> str:
    with zipfile.ZipFile(chemin) as z:
        noms = z.namelist()
        if extension == "docx":
            parties = ["word/document.xml"]
        elif extension == "pptx":
            numero = lambda n: int(re.sub(r"\D", "", n) or 0)  # noqa: E731
            parties = sorted(
                (n for n in noms if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=numero
            )
        elif extension == "xlsx":
            parties = ["xl/sharedStrings.xml"]
        else:  # odt, odp, ods
            parties = ["content.xml"]
        morceaux = []
        for nom in parties:
            if nom in noms:
                with z.open(nom) as f:  # lecture bornée : pas de bombe zip
                    morceaux.append(_xml_en_texte(_decoder(f.read(LECTURE_MAX))))
        return "\n".join(morceaux)


def _texte_pdf(chemin: Path, taille: int) -> str | None:
    outil = shutil.which("pdftotext")
    if not outil or taille > PDF_TAILLE_MAX:
        return None
    try:
        sortie = subprocess.run(
            [outil, "-q", "-enc", "UTF-8", "-l", str(PDF_PAGES_MAX), str(chemin), "-"],
            capture_output=True,
            timeout=PDF_DELAI_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        log.warning("Savoirs : PDF trop long à lire, gardé sans son texte")
        return None
    return _decoder(sortie.stdout)


def extraire_texte(chemin: Path, extension: str, taille: int) -> str | None:
    """Texte d'un fichier pour la recherche, ou None (image, format inconnu, illisible).
    PDF par `pdftotext` (poppler-utils), documents Office/OpenDocument par leur XML, le reste
    lu tel quel."""
    g = genre(extension)
    try:
        if g == "pdf":
            texte = _texte_pdf(chemin, taille)
        elif g in ("texte", "code"):
            with chemin.open("rb") as f:
                texte = _decoder(f.read(LECTURE_MAX))
        elif extension in ("docx", "pptx", "xlsx", "odt", "odp", "ods"):
            texte = _texte_zip(chemin, extension)
        else:
            return None
    except (OSError, zipfile.BadZipFile, KeyError, ValueError) as exc:
        log.info(
            "Savoirs : texte illisible (%s) pour un fichier .%s", type(exc).__name__, extension
        )
        return None
    return _propre(texte) if texte and texte.strip() else None


def mots_cles(texte: str, n: int = 6) -> list[str]:
    """Les mots les plus fréquents d'un texte (5 lettres et plus, présents au moins deux fois),
    sans accents : ce qui décrit le sujet d'un fichier."""
    compte = Counter(
        m for m in re.findall(r"[a-z]{5,}", sans_accents(texte).lower()) if m not in _MOTS_VIDES
    )
    return [m for m, c in compte.most_common(n) if c >= 2]


def construire_galaxie(fichiers: list[dict], notions_max: int = 4, fichiers_max: int = 15) -> dict:
    """La galaxie des cours, à partir des fichiers rangés dans une matière (`repo.pour_galaxie`).

    Nœuds : périodes (semestre, année), matières, notions (mots tirés du nom et du début du texte
    des fichiers, hors code) et fichiers les plus récents de chaque matière. Liens : période →
    matière, même matière d'une année à l'autre (`matiere_cle`), matière → notion (une notion
    partagée relie plusieurs matières), matière → fichier.
    """
    # Un fichier posé à la racine d'une période (`PCSI/fiche.pdf`) n'a pas de vraie matière.
    noms_periodes = {f["periode"].lower() for f in fichiers if f["periode"]}
    matieres: dict[tuple, dict] = {}
    for f in fichiers:
        if f["matiere"].lower() in noms_periodes:
            continue
        cle = (f["periode"], f["matiere"])
        m = matieres.setdefault(cle, {"fichiers": [], "mots": Counter()})
        m["fichiers"].append(f)
        texte = f["nom"] if f["genre"] == "code" else f"{f['nom']} {f['debut'] or ''}"
        m["mots"].update(
            w
            for w in re.findall(r"[a-z]{5,}", sans_accents(texte).lower())
            if w not in _MOTS_VIDES and w not in _MOTS_CODE
        )

    # Notions de chaque matière : ses mots propres (fréquents chez elle, rares ailleurs), et
    # jusqu'à 2 mots qu'elle partage avec quelques autres matières, qui relient la galaxie.
    forts = {cle: {w for w, c in m["mots"].items() if c >= 2} for cle, m in matieres.items()}
    present_chez = Counter(w for ws in forts.values() for w in ws)
    partage_max = max(3, len(matieres) // 8)
    propres: dict[tuple, list[str]] = {}
    partagees: set[str] = set()
    for cle, m in matieres.items():
        score = {
            w: m["mots"][w] * math.log(1 + len(matieres) / present_chez[w]) for w in forts[cle]
        }
        propres[cle] = sorted(score, key=lambda w: (-score[w], w))[:notions_max]
        partagees.update(
            sorted(
                (
                    w
                    for w in forts[cle]
                    if w not in propres[cle] and 2 <= present_chez[w] <= partage_max
                ),
                key=lambda w: (-m["mots"][w], w),
            )[:2]
        )
    # Chaque matière reçoit ses mots propres et ses 4 notions communes les plus fréquentes chez elle.
    choisies: dict[str, set] = {}
    for cle, m in matieres.items():
        communes = sorted(
            (w for w in forts[cle] & partagees if w not in propres[cle]),
            key=lambda w: (-m["mots"][w], w),
        )[:4]
        for w in propres[cle] + communes:
            choisies.setdefault(w, set()).add(cle)

    noeuds: list[dict] = []
    liens: list[dict] = []
    periodes: dict[str, int] = Counter()
    par_cle: dict[str, list[tuple[str, str | None]]] = {}
    for (periode, matiere), m in sorted(matieres.items(), key=lambda x: (x[0][0] or "", x[0][1])):
        mid = f"m:{periode or ''}|{matiere}"
        nb = len(m["fichiers"])
        noeuds.append(
            {
                "id": mid,
                "nom": matiere,
                "type": "matiere",
                "resume": f"{nb} fichier{'s' if nb > 1 else ''}"
                + (f" · {periode}" if periode else ""),
                "nb": nb,
            }
        )
        if periode:
            periodes[periode] += nb
            liens.append({"s": f"p:{periode}", "t": mid, "rel": "arbre"})
        cle_m = m["fichiers"][0]["matiere_cle"]
        if cle_m:
            par_cle.setdefault(cle_m, []).append((mid, periode))
        for w in sorted(w for w, chez in choisies.items() if (periode, matiere) in chez):
            liens.append({"s": mid, "t": f"n:{w}", "rel": "notion"})
        recents = sorted(m["fichiers"], key=lambda f: (f["modifie_le"], f["id"]), reverse=True)
        for f in recents[:fichiers_max]:
            noeuds.append(
                {"id": f"f:{f['id']}", "nom": f["nom"], "type": "fichier", "fichier": f["id"]}
            )
            liens.append({"s": mid, "t": f"f:{f['id']}", "rel": "fichier"})

    for periode, nb in sorted(periodes.items()):
        noeuds.append(
            {
                "id": f"p:{periode}",
                "nom": periode,
                "type": "periode",
                "resume": f"{nb} fichiers",
                "nb": nb,
            }
        )
    for w, chez in sorted(choisies.items()):
        noeuds.append(
            {
                "id": f"n:{w}",
                "nom": w,
                "type": "notion",
                "resume": f"Notion de {len(chez)} matière{'s' if len(chez) > 1 else ''}",
            }
        )
    for groupe in par_cle.values():
        for i, (a, pa) in enumerate(groupe):
            for b, pb in groupe[i + 1 :]:
                liens.append(
                    {
                        "s": a,
                        "t": b,
                        "rel": "matiere",
                        "pourquoi": f"Même matière : {pa or '?'} et {pb or '?'}",
                    }
                )
    return {"noeuds": noeuds, "liens": liens}


def requete_fts(mots: list[str], ou: bool) -> str:
    """Requête FTS5 sûre : chaque mot entre guillemets, en préfixe (« integr » trouve
    « intégrale »), tous requis (ET) ou l'un d'eux (OU)."""
    propres = [re.sub(r"[^\w]", "", sans_accents(m).lower()) for m in mots]
    return (" OR " if ou else " ").join(f'"{m}"*' for m in propres if m)


def a_indexer(dernier: dt.datetime | None, maintenant: dt.datetime) -> bool:
    """Réindexation automatique : tout de suite si l'index n'a jamais été fait, sinon une fois
    par nuit (entre 3 h et 7 h)."""
    if dernier is None:
        return True
    return maintenant.hour in HEURES_NUIT and dernier.date() < maintenant.date()


# ─── Indexation ──────────────────────────────────────────────────────

_verrou = threading.Lock()
_progression: dict = {"en_cours": False, "traites": 0, "bilan": None}
_arret = threading.Event()


def _parcourir(racine: Path):
    """(chemin absolu, chemin relatif « a/b/c.pdf ») des fichiers à indexer. Ne suit aucun lien
    symbolique : rien en dehors de la racine n'est lu."""
    for dossier, sous, fichiers in os.walk(racine, followlinks=False):
        sous[:] = sorted(s for s in sous if not ignore_dossier(s))
        for nom in sorted(fichiers):
            chemin = Path(dossier) / nom
            if ignore_fichier(nom) or chemin.is_symlink():
                continue
            yield chemin, chemin.relative_to(racine).as_posix()


def _fiche(racine: str, chemin: Path, relatif: str, taille: int, modifie_le: str) -> dict:
    extension = chemin.suffix.lower().lstrip(".")
    dossier = relatif.rpartition("/")[0]
    periode, matiere = classer(dossier)
    return {
        "racine": racine,
        "chemin": relatif,
        "dossier": dossier,
        "nom": chemin.name,
        "extension": extension,
        "genre": genre(extension),
        "periode": periode,
        "matiere": matiere,
        "matiere_cle": cle_matiere(matiere),
        "taille": taille,
        "modifie_le": modifie_le,
        "texte": extraire_texte(chemin, extension, taille),
    }


def _indexer_racine(racine: str, bilan: dict) -> None:
    with db_session() as conn:
        connus = repo.connus(conn, racine)
    vus: set[str] = set()
    lot: list[dict] = []

    def ecrire() -> None:
        with db_session() as conn:
            for f in lot:
                repo.enregistrer(conn, f)
        lot.clear()

    for chemin, relatif in _parcourir(Path(racine)):
        if _arret.is_set():
            return  # arrêt de Jarvis : on reprendra au prochain passage
        try:
            st = chemin.stat()
        except OSError:
            continue
        vus.add(relatif)
        modifie_le = dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
        ancien = connus.get(relatif)
        if ancien == (st.st_size, modifie_le):
            continue
        lot.append(_fiche(racine, chemin, relatif, st.st_size, modifie_le))
        bilan["modifies" if ancien else "ajoutes"] += 1
        _progression["traites"] += 1
        if len(lot) >= LOT:
            ecrire()
    ecrire()
    with db_session() as conn:
        bilan["supprimes"] += repo.supprimer_chemins(conn, racine, set(connus) - vus)
        repo.marquer_parcours(conn, racine, now_local().isoformat(timespec="seconds"))


def indexer() -> dict | None:
    """Met l'index à jour (fichiers nouveaux, modifiés, disparus). Une seule à la fois : si une
    indexation tourne déjà, renvoie None sans attendre. Bilan : ajoutés, modifiés, supprimés,
    racines absentes."""
    if not _verrou.acquire(blocking=False):
        return None
    _arret.clear()  # un arrêt demandé avant ce passage ne le concerne pas
    _progression.update(en_cours=True, traites=0)
    bilan = {"ajoutes": 0, "modifies": 0, "supprimes": 0, "absentes": [], "fin": None}
    try:
        reglees = racines()
        with db_session() as conn:
            bilan["supprimes"] += repo.oublier_racines_sauf(conn, reglees)
        for racine in reglees:
            if not Path(racine).is_dir():
                bilan["absentes"].append(Path(racine).name)
                continue
            _indexer_racine(racine, bilan)
        bilan["fin"] = now_local().isoformat(timespec="seconds")
        log.info(
            "Savoirs : index à jour (%d ajoutés, %d modifiés, %d retirés)",
            bilan["ajoutes"],
            bilan["modifies"],
            bilan["supprimes"],
        )
        return bilan
    finally:
        _progression.update(en_cours=False, bilan=bilan)
        _verrou.release()


def actualiser() -> bool:
    """Lance l'indexation en tâche de fond (bouton « Actualiser »). False si elle tourne déjà
    ou si aucun dossier n'est réglé."""
    if _progression["en_cours"] or not racines():
        return False

    def tache() -> None:
        try:
            indexer()
        except Exception:
            log.exception("Savoirs : indexation impossible")

    threading.Thread(target=tache, name="savoirs", daemon=True).start()
    return True


def _dernier_parcours() -> dt.datetime | None:
    with db_session() as conn:
        dates = [e["parcouru_le"] for e in repo.etat_racines(conn).values() if e["parcouru_le"]]
    return dt.datetime.fromisoformat(min(dates)) if dates else None


def demarrer(intervalle: float = 1800) -> bool:
    """Réindexe chaque nuit (et tout de suite la première fois). Lanceur seulement
    (`JARVIS_QUOTIDIEN=1`), et seulement si des dossiers sont réglés."""
    if os.environ.get("JARVIS_QUOTIDIEN") != "1" or not racines():
        return False
    _arret.clear()

    def boucle() -> None:
        while not _arret.is_set():
            try:
                if a_indexer(_dernier_parcours(), now_local()):
                    indexer()
            except Exception:  # base occupée, disque débranché… : nouvel essai au tour suivant
                log.exception("Savoirs : indexation de la nuit impossible")
            _arret.wait(intervalle)

    threading.Thread(target=boucle, name="savoirs-nuit", daemon=True).start()
    return True


def arreter() -> None:
    _arret.set()


# ─── Lecture pour l'interface ────────────────────────────────────────


def _numeros() -> dict[str, int]:
    return {r: i for i, r in enumerate(racines())}


def _courte(f: dict, numeros: dict[str, int]) -> dict:
    """Fiche courte d'un fichier pour l'interface : la racine devient son numéro de réglage
    (le chemin absolu ne sort pas de l'API)."""
    sortie = {k: v for k, v in f.items() if k not in ("racine", "texte", "matiere_cle")}
    sortie["racine"] = numeros.get(f["racine"], -1)
    if "extrait" in sortie:
        sortie["extrait"] = sortie["extrait"] or ""
    return sortie


def etat() -> dict:
    with db_session() as conn:
        par_racine = repo.etat_racines(conn)
    liste = [
        {
            "numero": i,
            "nom": Path(r).name,
            "present": Path(r).is_dir(),
            "nb": par_racine.get(r, {}).get("nb", 0),
            "parcouru_le": par_racine.get(r, {}).get("parcouru_le"),
        }
        for i, r in enumerate(racines())
    ]
    return {
        "racines": liste,
        "total": sum(r["nb"] for r in liste),
        "en_cours": _progression["en_cours"],
        "traites": _progression["traites"],
        "bilan": _progression["bilan"],
        "lecture_pdf": shutil.which("pdftotext") is not None,
    }


def _dossier_valide(dossier: str) -> str:
    parties = [p for p in (dossier or "").replace("\\", "/").split("/") if p]
    if any(p in (".", "..") for p in parties) or len(dossier) > 1000:
        raise SavoirsInvalide("Dossier invalide.")
    return "/".join(parties)


def tableau(racine: int | None, dossier: str) -> dict:
    """État de l'index et contenu d'un dossier : sous-dossiers (avec leur nombre de fichiers) et
    fichiers. Sans racine : la liste des racines."""
    e = etat()
    sortie = {"etat": e, "racine": racine, "dossier": "", "fil": [], "dossiers": [], "fichiers": []}
    if racine is None:
        sortie["dossiers"] = [
            {"nom": r["nom"], "racine": r["numero"], "dossier": "", "nb": r["nb"]}
            for r in e["racines"]
        ]
        return sortie
    reglees = racines()
    if not 0 <= racine < len(reglees):
        raise SavoirsInvalide("Ce dossier n'est plus dans les réglages.")
    dossier = _dossier_valide(dossier)
    chemin_racine = reglees[racine]
    with db_session() as conn:
        sous = repo.sous_dossiers(conn, chemin_racine, dossier)
        fichiers = repo.fichiers_du_dossier(conn, chemin_racine, dossier)
    profondeur = len(dossier.split("/")) if dossier else 0
    enfants: dict[str, int] = {}
    for d, nb in sous:
        nom = d.split("/")[profondeur]
        enfants[nom] = enfants.get(nom, 0) + nb
    numeros = _numeros()
    parties = dossier.split("/") if dossier else []
    sortie.update(
        dossier=dossier,
        fil=[{"nom": Path(chemin_racine).name, "dossier": ""}]
        + [{"nom": p, "dossier": "/".join(parties[: i + 1])} for i, p in enumerate(parties)],
        dossiers=[
            {
                "nom": nom,
                "racine": racine,
                "dossier": f"{dossier}/{nom}" if dossier else nom,
                "nb": nb,
            }
            for nom, nb in sorted(enfants.items(), key=lambda x: x[0].lower())
        ],
        fichiers=[_courte(f, numeros) for f in fichiers],
    )
    return sortie


def fiche(fichier_id: int) -> dict | None:
    """Un fichier, son aperçu texte et ses fichiers reliés : même dossier, même matière ailleurs
    (autre semestre, autre année), même sujet (mots-clés communs, hors de son dossier)."""
    with db_session() as conn:
        f = repo.fichier(conn, fichier_id)
        if not f:
            return None
        cles = mots_cles(f"{f['nom']} {f['texte'] or ''}")
        sujet = []
        if cles:
            sujet = repo.rechercher(
                conn,
                requete_fts(cles, ou=True),
                6,
                sauf_dossier=(f["racine"], f["dossier"]),
                sauf_id=f["id"],
            )
        dossier = repo.voisins_du_dossier(conn, f, 12)
        matiere = repo.meme_matiere(conn, f, 8)
    numeros = _numeros()
    sortie = _courte(f, numeros)
    sortie["apercu"] = (f["texte"] or "")[:APERCU_MAX] or None
    sortie["ouvrable"] = f["extension"] in _DANS_LE_NAVIGATEUR or f["genre"] in ("texte", "code")
    sortie["relies"] = {
        "dossier": [_courte(x, numeros) for x in dossier],
        "matiere": [_courte(x, numeros) for x in matiere],
        "sujet": [_courte(x, numeros) for x in sujet],
        "mots_cles": cles,
    }
    return sortie


def rechercher(question: str, limite: int = 40) -> list[dict]:
    """Fichiers dont le nom, le chemin ou le texte contiennent tous les mots cherchés."""
    mots = re.findall(r"\w+", question)[:12]
    if not mots:
        return []
    with db_session() as conn:
        try:
            trouves = repo.rechercher(conn, requete_fts(mots, ou=False), limite)
        except sqlite3.OperationalError:  # requête que FTS5 refuse : aucun résultat
            return []
    numeros = _numeros()
    return [_courte(f, numeros) for f in trouves]


GALAXIE_DEBUT = 4000  # caractères de chaque fichier lus pour trouver les notions
_galaxie: dict = {"signature": None, "valeur": None}


def galaxie() -> dict:
    """La galaxie des cours (`construire_galaxie`), recalculée seulement quand l'index change :
    le calcul lit le début de chaque fichier, ce qui prend quelques secondes sur le serveur."""
    with db_session() as conn:
        signature = repo.signature(conn)
        if _galaxie["signature"] == signature:
            return _galaxie["valeur"]
        fichiers = repo.pour_galaxie(conn, GALAXIE_DEBUT)
    valeur = construire_galaxie(fichiers)
    _galaxie.update(signature=signature, valeur=valeur)
    return valeur


def contenu(fichier_id: int, telecharger: bool) -> tuple[Path, str, str, str] | None:
    """(chemin, type, nom, « inline » ou « attachment ») pour envoyer le fichier.

    Le chemin vient de l'index, mais il est revérifié : la racine doit être encore réglée et le
    fichier, une fois les liens résolus, rester à l'intérieur (pas de traversée de dossiers).
    None si le fichier est introuvable ou hors de sa racine.
    """
    with db_session() as conn:
        f = repo.fichier(conn, fichier_id)
    if not f or f["racine"] not in racines():
        return None
    racine = Path(f["racine"]).resolve()
    chemin = (racine / f["chemin"]).resolve()
    if not chemin.is_relative_to(racine) or not chemin.is_file():
        return None
    if not telecharger and f["extension"] in _DANS_LE_NAVIGATEUR:
        return chemin, _DANS_LE_NAVIGATEUR[f["extension"]], f["nom"], "inline"
    if not telecharger and f["genre"] in ("texte", "code"):
        return chemin, "text/plain; charset=utf-8", f["nom"], "inline"
    return chemin, "application/octet-stream", f["nom"], "attachment"


def pour_claude(conn: sqlite3.Connection, mots: set[str], limite: int = 6) -> list[tuple[str, str]]:
    """Extraits des fichiers de cours qui parlent de la question, pour « Demande à Jarvis » :
    (source « Cours/UTC/GI03/AI38/TD1.pdf », extrait). Liste vide si rien ne correspond."""
    utiles = sorted((m for m in mots if len(m) >= 4), key=len, reverse=True)[:12]
    if not utiles:
        return []
    try:
        trouves = repo.rechercher(conn, requete_fts(utiles, ou=True), limite, jetons=64)
    except sqlite3.OperationalError:
        return []
    reglees = set(racines())
    return [
        (
            f"{Path(f['racine']).name}/{f['chemin']}",
            (f["extrait"] or "").replace(repo.DEBUT_MARQUE, "").replace(repo.FIN_MARQUE, ""),
        )
        for f in trouves
        if f["racine"] in reglees
    ]
