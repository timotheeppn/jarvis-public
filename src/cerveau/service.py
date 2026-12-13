"""Note du jour en base : ajout de texte, analyse idempotente, validation et annulation.

Règles :

- le texte de la note n'est jamais modifié : on ajoute des morceaux (`notes_jour`) ; la note du
  jour est leur concaténation, chaque morceau commençant un nouveau bloc ;
- l'analyse est rejouée sur toute la note à chaque ajout ; l'empreinte des blocs évite les
  doublons. Un bloc disparu (ou changé) passe à « ignore » et ses propositions non traitées sont
  retirées ; une proposition déjà validée ou refusée le même jour n'est pas reproposée ;
- valider une tâche l'écrit dans une table existante (`destination`) ; une séance va dans
  `journal_seances`, une mesure (poids, lever…) dans `journal_quotidien` ; chaque validation ou
  refus est noté dans `actions` et peut être annulé ;
- le texte libre que l'analyse sans IA ne comprend pas est trié par Claude (`trier`, voir
  `src/cerveau/ia.py`) : ses propositions remplacent la proposition « À qualifier » du bloc.

Les fonctions prennent une connexion (`conn`) : l'appelant décide de la transaction.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3

from src.cerveau import analyse, ia, regles
from src.core.tz import now_local
from src.database.connection import db_session
from src.repositories import journal as journal_repo
from src.services import journal as journal_svc

SOURCES = ("pc", "telephone", "tablette")
STATUTS = ("proposee", "validee", "refusee")
TEXTE_MAX = 20_000
SECTION_TODO = "Note du jour"
_MODIFIABLES = (
    "type",
    "titre",
    "axe",
    "projet",
    "echeance",
    "duree_min",
    "priorite",
    "genre",
    "objectif_id",
    "heure",
    "heure_fin",
    "details",
)
# Types qu'on peut choisir à la main ; une mesure ne se crée que par Claude (il faut un champ).
TYPES_CHOISIS = (*analyse.TYPES, "seance")
# Corrections propres à une séance ou à une mesure, rangées dans `details`.
_DETAILS = ("categorie", "exercices", "valeur")
# « type = ?, titre = ?, … » : colonnes modifiables, dans l'ordre de _MODIFIABLES.
_SET_MODIFIABLES = ", ".join(f"{k} = ?" for k in _MODIFIABLES)


class NoteInvalide(ValueError):
    """Saisie refusée (422) : message en français, affichable tel quel."""


class ActionImpossible(RuntimeError):
    """Action impossible dans l'état courant (409)."""


# ── Note et analyse ────────────────────────────────────────────────────────────


def texte_du_jour(conn: sqlite3.Connection, jour: str) -> str:
    morceaux = conn.execute(
        "SELECT texte FROM notes_jour WHERE date_note = ? ORDER BY id", (jour,)
    ).fetchall()
    return "\n\n".join(m[0] for m in morceaux)


def ajouter(
    conn: sqlite3.Connection,
    jour: str,
    texte: str,
    source: str = "pc",
    maintenant: dt.datetime | None = None,
) -> None:
    """Ajoute un morceau à la note du jour puis réanalyse la note. `maintenant` : heure locale de
    l'ajout (par défaut, l'heure courante), pour la règle de la nuit (regles.R-NUIT)."""
    if source not in SOURCES:
        raise NoteInvalide(f"Source inconnue : {source!r} (pc, telephone ou tablette).")
    texte = (texte or "").strip()
    if not texte:
        raise NoteInvalide("La note est vide.")
    if len(texte) > TEXTE_MAX:
        raise NoteInvalide(f"Note trop longue : {TEXTE_MAX} caractères au plus par ajout.")
    conn.execute(
        "INSERT INTO notes_jour (date_note, texte, source, ajoute_le) VALUES (?, ?, ?, ?)",
        (jour, texte, source, f"{maintenant or now_local():%Y-%m-%d %H:%M:%S}"),
    )
    ingerer(conn, jour, now_local() if maintenant is None else maintenant)
    retirer_doublons(conn, jour)


def retirer_doublons(conn: sqlite3.Connection, jour: str) -> int:
    """Retire les propositions en attente du jour déjà enregistrées ailleurs (par la discussion
    avec Jarvis, ou à la main) : même mesure déjà dans le journal, tâche ouverte du même titre,
    rendez-vous le même jour à la même heure. Renvoie le nombre de propositions retirées."""
    retirees = 0
    for r in conn.execute(
        "SELECT p.id, p.type, p.titre, p.echeance, p.heure, p.details FROM propositions p "
        "JOIN note_blocs b ON b.id = p.bloc_id WHERE b.date_note = ? AND p.statut = 'proposee' "
        "AND p.type IN ('mesure', 'tache', 'rdv')",
        (jour,),
    ).fetchall():
        if r["type"] == "mesure":
            d = json.loads(r["details"] or "{}")
            ligne = journal_repo.lire(conn, r["echeance"] or jour) or {}
            deja = d.get("champ") in ligne and ligne[d["champ"]] == d.get("valeur")
        elif r["type"] == "tache":
            deja = conn.execute(
                "SELECT 1 FROM taches WHERE statut IN ('todo', 'en_cours') AND lower(titre) = lower(?)",
                (r["titre"],),
            ).fetchone()
        else:
            deja = (
                r["heure"]
                and conn.execute(
                    "SELECT 1 FROM rendez_vous WHERE date = ? AND heure_debut = ?",
                    (r["echeance"] or jour, r["heure"]),
                ).fetchone()
            )
        if deja:
            conn.execute("DELETE FROM propositions WHERE id = ?", (r["id"],))
            retirees += 1
    return retirees


def objectif_par_mot(conn: sqlite3.Connection, mot: str) -> int | None:
    """Objectif en cours dont le titre contient le mot écrit après « # » (sans accents ni
    majuscules, « - » ou « _ » valent une espace) ; le plus récent si plusieurs. None sinon."""
    cherche = analyse.sans_accents(mot).replace("-", " ").replace("_", " ")
    for oid, titre in conn.execute(
        "SELECT id, titre FROM objectifs WHERE statut NOT IN ('abandonne', 'termine') ORDER BY id DESC"
    ):
        if cherche in analyse.sans_accents(titre):
            return oid
    return None


def _cle(type_: str, titre: str) -> tuple[str, str]:
    return type_, re.sub(r"\s+", " ", analyse.sans_accents(titre)).strip()


def ingerer(conn: sqlite3.Connection, jour: str, maintenant: dt.datetime | None = None) -> dict:
    """Analyse la note du jour et enregistre les nouveaux blocs et propositions.

    Idempotent : réingérer la même note ne crée rien. Renvoie le nombre de blocs créés et retirés.
    Les nouveaux blocs sont lus à l'heure `maintenant` (règle de la nuit, regles.R-NUIT).
    """
    ref, defaut = regles.references(dt.date.fromisoformat(jour), maintenant)
    ecrit = f"{maintenant:%Y-%m-%d %H:%M:%S}" if maintenant else None
    blocs = analyse.analyser(texte_du_jour(conn, jour), ref, defaut)
    vus = {b.empreinte for b in blocs}
    existants = {
        r["empreinte"]: r
        for r in conn.execute(
            "SELECT id, empreinte, statut FROM note_blocs WHERE date_note = ?", (jour,)
        )
    }
    # Blocs disparus : plus rien à proposer (les propositions déjà traitées sont gardées).
    retires = 0
    for empreinte, r in existants.items():
        if empreinte not in vus and r["statut"] != "ignore":
            conn.execute("UPDATE note_blocs SET statut = 'ignore' WHERE id = ?", (r["id"],))
            conn.execute(
                "DELETE FROM propositions WHERE bloc_id = ? AND statut = 'proposee'", (r["id"],)
            )
            retires += 1
    deja_traitees = {
        _cle(r["type"], r["titre"])
        for r in conn.execute(
            "SELECT p.type, p.titre FROM propositions p JOIN note_blocs b ON b.id = p.bloc_id "
            "WHERE b.date_note = ? AND p.statut != 'proposee'",
            (jour,),
        )
    }
    crees = 0
    for bloc in blocs:
        ancien = existants.get(bloc.empreinte)
        if ancien is not None:
            conn.execute("UPDATE note_blocs SET ordre = ? WHERE id = ?", (bloc.ordre, ancien["id"]))
            continue
        statut = "en_attente" if bloc.en_attente else "traite"
        bloc_id = conn.execute(
            "INSERT INTO note_blocs (date_note, ordre, texte, empreinte, statut, cree_le) "
            "VALUES (?, ?, ?, ?, ?, COALESCE(?, datetime('now', 'localtime')))",
            (jour, bloc.ordre, bloc.texte, bloc.empreinte, statut, ecrit),
        ).lastrowid
        crees += 1
        for p in bloc.propositions:
            if _cle(p.type, p.titre) in deja_traitees:
                continue
            titre, objectif_id = p.titre, None
            if p.objectif:
                objectif_id = objectif_par_mot(conn, p.objectif)
                if objectif_id is None:  # objectif introuvable : la marque reste visible
                    titre = f"{titre} #{p.objectif}"
            conn.execute(
                "INSERT INTO propositions (bloc_id, type, axe, projet, titre, echeance, duree_min, "
                "priorite, fait, genre, objectif_id, heure, heure_fin) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    bloc_id,
                    p.type,
                    p.axe,
                    p.projet,
                    titre,
                    p.echeance,
                    p.duree_min,
                    p.priorite,
                    int(p.fait),
                    p.genre,
                    objectif_id,
                    p.heure,
                    p.heure_fin,
                ),
            )
    return {"crees": crees, "retires": retires}


# ── Lecture ────────────────────────────────────────────────────────────────────

_COLONNES_PROPOSITION = (
    "SELECT p.*, b.date_note, "
    "  (SELECT a.id FROM actions a WHERE a.proposition_id = p.id AND a.annulee_le IS NULL "
    "   ORDER BY a.id DESC LIMIT 1) AS action_id "
    "FROM propositions p JOIN note_blocs b ON b.id = p.bloc_id "
)


def _proposition(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["fait"] = bool(d["fait"])
    d["details"] = json.loads(d["details"]) if d.get("details") else None
    return d


def _sql(p: dict) -> tuple:
    """Valeurs des colonnes modifiables, dans l'ordre de _MODIFIABLES (`details` en JSON)."""
    return tuple(
        json.dumps(p.get(k), ensure_ascii=False)
        if k == "details" and p.get(k) is not None
        else p.get(k)
        for k in _MODIFIABLES
    )


def proposition(conn: sqlite3.Connection, proposition_id: int) -> dict | None:
    r = conn.execute(_COLONNES_PROPOSITION + "WHERE p.id = ?", (proposition_id,)).fetchone()
    return _proposition(r) if r else None


def propositions(conn: sqlite3.Connection, statut: str | None = None) -> list[dict]:
    if statut is not None and statut not in STATUTS:
        raise NoteInvalide(f"Statut inconnu : {statut!r} (proposee, validee ou refusee).")
    sql = _COLONNES_PROPOSITION + ("WHERE p.statut = ? " if statut else "")
    sql += "ORDER BY b.date_note DESC, b.ordre, p.id"
    return [_proposition(r) for r in conn.execute(sql, (statut,) if statut else ())]


def etat_jour(conn: sqlite3.Connection, jour: str) -> dict:
    """Tout ce que la page « Note du jour » affiche pour un jour."""
    morceaux = [
        dict(r)
        for r in conn.execute(
            "SELECT id, texte, source, ajoute_le FROM notes_jour WHERE date_note = ? ORDER BY id",
            (jour,),
        )
    ]
    blocs = [
        dict(r)
        for r in conn.execute(
            "SELECT id, ordre, texte, statut FROM note_blocs WHERE date_note = ? AND statut != 'ignore' "
            "ORDER BY ordre",
            (jour,),
        )
    ]
    props = [
        _proposition(r)
        for r in conn.execute(
            _COLONNES_PROPOSITION + "WHERE b.date_note = ? ORDER BY b.ordre, p.id", (jour,)
        )
    ]
    return {
        "date": jour,
        "texte": "\n\n".join(m["texte"] for m in morceaux),
        "morceaux": morceaux,
        "blocs": blocs,
        "propositions": props,
        "ia": ia.programme() is not None,
        "categories_sport": list(journal_svc.CATEGORIES_SPORT),
    }


# ── Validation, refus, annulation ──────────────────────────────────────────────


def _verifier_modifs(modifs: dict) -> dict:
    """Corrections faites avant de valider (type, titre, échéance…), vérifiées une par une."""
    propres = {k: v for k, v in modifs.items() if k in _MODIFIABLES and k != "details"}
    if "type" in propres and propres["type"] not in TYPES_CHOISIS:
        raise NoteInvalide(f"Type inconnu : {propres['type']!r}.")
    if "titre" in propres:
        titre = (propres["titre"] or "").strip()
        if not titre or len(titre) > 500:
            raise NoteInvalide("Titre : obligatoire, 500 caractères au plus.")
        propres["titre"] = titre
    if propres.get("axe") is not None and propres["axe"] not in analyse.AXES:
        raise NoteInvalide(f"Axe inconnu : {propres['axe']!r} (etudes, aviation, corps ou perso).")
    if propres.get("echeance") is not None:
        try:
            propres["echeance"] = dt.date.fromisoformat(propres["echeance"]).isoformat()
        except ValueError as exc:
            raise NoteInvalide("Échéance invalide (format AAAA-MM-JJ).") from exc
    if propres.get("priorite") is not None and propres["priorite"] not in (1, 2, 3, 4):
        raise NoteInvalide("Priorité : de 1 (urgent) à 4.")
    if propres.get("projet") is not None:
        propres["projet"] = propres["projet"].strip().lstrip("+").lower() or None
    for cle in ("heure", "heure_fin"):
        if propres.get(cle) is not None:
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", propres[cle]):
                raise NoteInvalide("Heure invalide (format HH:MM).")
    if propres.get("genre") is not None and propres["genre"] not in ("devoir", "examen"):
        raise NoteInvalide(f"Genre inconnu : {propres['genre']!r} (devoir ou examen).")
    return propres


def destination(conn: sqlite3.Connection, p: dict) -> tuple[str, dict] | None:
    """Table où écrire une tâche validée, et les valeurs à y écrire. None : rien à écrire.

    - projet « nlh », ou nom d'un projet de la table `projets` → `projet_todo` (to-do du projet,
      section « Note du jour ») ;
    - « Devoir: » ou « Examen: » (genre), ou @etudes avec une échéance → `taches` en devoir ou
      examen (page École, rappel du compagnon) ; date obligatoire ; le cours est rattaché si son
      code (ex. MT90) figure dans le titre ;
    - toute autre tâche → `taches`, rattachée à l'objectif choisi (`#mot` ou à la validation) :
      page Objectifs, dans l'objectif ou dans « Tâches » s'il n'y en a pas.
    - un rendez-vous → `rendez_vous` (jour, heures), puis l'agenda (app Calendrier) ;
    Décisions, idées et choses apprises restent dans `propositions` à cette étape.
    """
    if p["type"] == "rdv":
        if not p.get("echeance"):
            raise ActionImpossible("Un rendez-vous a besoin d'une date.")
        fin = (
            p.get("heure_fin")
            if p.get("heure") and (p.get("heure_fin") or "") > p["heure"]
            else None
        )
        return "rendez_vous", {
            "titre": p["titre"][:200],
            "date": p["echeance"],
            "heure_debut": p.get("heure"),
            "heure_fin": fin,
            "description": f"Note du jour du {p['date_note']}",
        }
    if p["type"] != "tache":
        return None
    if p.get("projet"):
        cle = None
        if p["projet"] == "nlh":
            cle = "nlh"
        else:
            r = conn.execute(
                "SELECT id FROM projets WHERE lower(titre) = ? ORDER BY id LIMIT 1", (p["projet"],)
            ).fetchone()
            cle = str(r[0]) if r else None
        if cle:
            return "projet_todo", {"projet": cle, "libelle": p["titre"], "fait": int(p["fait"])}
    description = [f"Note du jour du {p['date_note']}"]
    if p.get("duree_min"):
        description.append(f"durée estimée : {p['duree_min']} min")
    if p.get("projet"):
        description.append(f"projet : +{p['projet']}")
    valeurs = {
        "titre": p["titre"][:200],
        "description": " · ".join(description),
        "priorite": min(p.get("priorite") or 3, 3),  # `taches` va de 1 à 3 : 4 devient 3
        "date_echeance": p.get("echeance"),
        "statut": "fait" if p["fait"] else "todo",
        "genre": None,
        "cours_id": None,
        "objectif_id": p.get("objectif_id"),
    }
    genre = p.get("genre") or ("devoir" if p.get("axe") == "etudes" and p.get("echeance") else None)
    if genre:
        if not p.get("echeance"):  # la page École classe par date : il en faut une
            raise ActionImpossible(
                f"Un {genre} a besoin d'une date (ex. « vendredi », « le 12/01 »)."
            )
        valeurs["genre"] = genre
        for cours_id, code in conn.execute(
            "SELECT id, code FROM cours_ecole WHERE semestre IS NOT NULL ORDER BY en_cours DESC, id DESC"
        ):
            if re.search(rf"\b{re.escape(code)}\b", p["titre"], re.I):
                valeurs["cours_id"] = cours_id
                break
    return "taches", valeurs


def _ecrire(conn: sqlite3.Connection, table: str, v: dict) -> int:
    if table == "rendez_vous":
        return conn.execute(
            "INSERT INTO rendez_vous (titre, date, heure_debut, heure_fin, description) "
            "VALUES (:titre, :date, :heure_debut, :heure_fin, :description)",
            v,
        ).lastrowid
    if table == "projet_todo":
        ordre = conn.execute(
            "SELECT COALESCE(MAX(ordre), 0) + 1 FROM projet_todo WHERE projet = ?", (v["projet"],)
        ).fetchone()[0]
        return conn.execute(
            "INSERT INTO projet_todo (projet, section, ordre, libelle, fait) VALUES (?, ?, ?, ?, ?)",
            (v["projet"], SECTION_TODO, ordre, v["libelle"], v["fait"]),
        ).lastrowid
    return conn.execute(
        "INSERT INTO taches (titre, description, priorite, date_echeance, statut, completed_at, genre, "
        "cours_id, objectif_id) "
        "VALUES (?, ?, ?, ?, ?, CASE WHEN ? = 'fait' THEN datetime('now', 'localtime') END, ?, ?, ?)",
        (
            v["titre"],
            v["description"],
            v["priorite"],
            v["date_echeance"],
            v["statut"],
            v["statut"],
            v["genre"],
            v["cours_id"],
            v["objectif_id"],
        ),
    ).lastrowid


def _a_traiter(conn: sqlite3.Connection, proposition_id: int) -> dict:
    p = proposition(conn, proposition_id)
    if p is None:
        raise LookupError("Proposition introuvable")
    if p["statut"] != "proposee":
        raise ActionImpossible(
            f"Proposition déjà {'validée' if p['statut'] == 'validee' else 'refusée'}."
        )
    return p


def _instantane(p: dict) -> str:
    return json.dumps({k: p[k] for k in (*_MODIFIABLES, "statut")}, ensure_ascii=False)


def valider(conn: sqlite3.Connection, proposition_id: int, modifs: dict | None = None) -> int:
    """Valide une proposition (avec d'éventuelles corrections) ; renvoie l'id de l'action."""
    p = _a_traiter(conn, proposition_id)
    avant = _instantane(p)
    modifs = modifs or {}
    p.update(_verifier_modifs(modifs))
    if p["type"] == "inconnu":
        raise ActionImpossible("Choisis d'abord un type (tâche, décision, idée ou appris).")
    if p["type"] in ("seance", "mesure"):
        p["details"] = _verifier_details(p, {k: modifs[k] for k in _DETAILS if k in modifs})
    if (
        p.get("objectif_id") is not None
        and not conn.execute("SELECT 1 FROM objectifs WHERE id = ?", (p["objectif_id"],)).fetchone()
    ):
        raise NoteInvalide("Objectif introuvable.")
    if p["type"] in ("seance", "mesure"):
        table, ligne_id = _ecrire_journal(conn, p)
    else:
        cible = destination(conn, p)
        if cible and cible[0] == "taches" and cible[1]["genre"]:
            p["genre"] = cible[1]["genre"]  # « @etudes » daté : devoir, gardé sur la proposition
        table, ligne_id = (cible[0], _ecrire(conn, *cible)) if cible else (None, None)
    conn.execute(
        f"UPDATE propositions SET {_SET_MODIFIABLES}, statut = 'validee', destination_table = ?, "
        "destination_id = ?, maj_le = datetime('now', 'localtime') WHERE id = ?",
        (*_sql(p), table, ligne_id, proposition_id),
    )
    return conn.execute(
        "INSERT INTO actions (proposition_id, genre, table_cible, ligne_id, avant) VALUES (?, 'valider', ?, ?, ?)",
        (proposition_id, table, ligne_id, avant),
    ).lastrowid


def refuser(conn: sqlite3.Connection, proposition_id: int) -> int:
    p = _a_traiter(conn, proposition_id)
    conn.execute(
        "UPDATE propositions SET statut = 'refusee', maj_le = datetime('now', 'localtime') WHERE id = ?",
        (proposition_id,),
    )
    return conn.execute(
        "INSERT INTO actions (proposition_id, genre, avant) VALUES (?, 'refuser', ?)",
        (proposition_id, _instantane(p)),
    ).lastrowid


def annuler(conn: sqlite3.Connection, action_id: int) -> int:
    """Annule une validation (supprime la ligne écrite) ou un refus ; la proposition redevient
    « proposee » telle qu'avant. Renvoie l'id de la proposition."""
    a = conn.execute("SELECT * FROM actions WHERE id = ?", (action_id,)).fetchone()
    if a is None:
        raise LookupError("Action introuvable")
    if a["annulee_le"] is not None:
        raise ActionImpossible("Action déjà annulée.")
    derniere = conn.execute(
        "SELECT MAX(id) FROM actions WHERE proposition_id = ?", (a["proposition_id"],)
    ).fetchone()[0]
    if derniere != action_id:
        raise ActionImpossible("Une action plus récente existe sur cette proposition.")
    if a["table_cible"] in ("journal_seances", "journal_quotidien"):
        _defaire_journal(conn, proposition(conn, a["proposition_id"]), a["ligne_id"])
    elif a["table_cible"] in ("taches", "projet_todo", "rendez_vous") and a["ligne_id"] is not None:
        # nom de table pris dans la liste fermée ci-dessus, jamais dans la saisie
        conn.execute(f"DELETE FROM {a['table_cible']} WHERE id = ?", (a["ligne_id"],))
    avant = json.loads(a["avant"])
    conn.execute(
        f"UPDATE propositions SET {_SET_MODIFIABLES}, statut = ?, destination_table = NULL, "
        "destination_id = NULL, maj_le = datetime('now', 'localtime') WHERE id = ?",
        # .get : les actions plus anciennes n'ont pas toutes les colonnes (genre, details…)
        (*_sql(avant), avant["statut"], a["proposition_id"]),
    )
    conn.execute(
        "UPDATE actions SET annulee_le = datetime('now', 'localtime') WHERE id = ?", (action_id,)
    )
    return a["proposition_id"]


# ── Séances et mesures : écrites dans le journal ───────────────────────────────


def _verifier_details(p: dict, modifs: dict) -> dict:
    """Détails d'une séance (catégorie, exercices) ou d'une mesure (champ, valeur), avec les
    corrections faites avant de valider."""
    details = dict(p.get("details") or {})
    if p["type"] == "seance":
        categorie = modifs.get("categorie", details.get("categorie")) or "Autre"
        if categorie not in journal_svc.CATEGORIES_SPORT:
            raise NoteInvalide(f"Catégorie de séance inconnue : {categorie!r}.")
        exercices = modifs.get("exercices", details.get("exercices"))
        exercices = (exercices or "").strip()[:1000] or None
        return {**details, "categorie": categorie, "exercices": exercices}
    champ = details.get("champ")
    if champ not in ia.CHAMPS_MESURE:
        raise ActionImpossible("Mesure sans champ : refuse-la et écris-la dans le journal.")
    valeur = ia.valeur_mesure(champ, modifs.get("valeur", details.get("valeur")))
    if valeur is None:
        raise NoteInvalide(f"Valeur invalide pour « {ia.CHAMPS_MESURE[champ]} ».")
    if "valeur" in modifs and "titre" not in modifs:
        p["titre"] = ia.titre_mesure(champ, valeur)
    return {**details, "valeur": valeur}


def _ecrire_journal(conn: sqlite3.Connection, p: dict) -> tuple[str, int | None]:
    """Écrit une séance ou une mesure validée dans le journal du jour concerné.

    Garde dans `details` de quoi l'annuler : la ligne du jour a-t-elle été créée, et la valeur
    d'avant d'une mesure."""
    jour = p.get("echeance") or p["date_note"]
    existait = journal_repo.lire(conn, jour) is not None
    details = p["details"]
    details["ligne_creee"] = not existait
    if p["type"] == "seance":
        conn.execute("INSERT OR IGNORE INTO journal_quotidien (date_entry) VALUES (?)", (jour,))
        seance = {
            "categorie": details["categorie"],
            "duree_min": p.get("duree_min"),
            "notes": details.get("exercices") or p["titre"],
        }
        return "journal_seances", journal_repo.ajouter_seance(conn, jour, seance)
    champ = details["champ"]
    details["avant"] = journal_repo.lire(conn, jour)[champ] if existait else None
    journal_repo.ecrire_colonne(conn, jour, champ, details["valeur"])
    _apres_heure(conn, jour, champ)
    return "journal_quotidien", None


def _apres_heure(conn: sqlite3.Connection, jour: str, champ: str) -> None:
    """Un lever ou un coucher change le sommeil de la nuit (lever) ou du lendemain (coucher)."""
    if champ in ("lever", "coucher"):
        lendemain = (dt.date.fromisoformat(jour) + dt.timedelta(days=1)).isoformat()
        journal_svc._recalculer_sommeil(conn, jour)
        journal_svc._recalculer_sommeil(conn, lendemain)


def _defaire_journal(conn: sqlite3.Connection, p: dict, seance_id: int | None) -> None:
    """Annule une séance ou une mesure validée ; supprime la ligne du jour si on l'avait créée
    et qu'elle est restée vide."""
    details = p.get("details") or {}
    jour = p.get("echeance") or p["date_note"]
    if p["type"] == "seance":
        if seance_id is not None:
            journal_repo.supprimer_seance(conn, seance_id)
    else:
        journal_repo.ecrire_colonne(conn, jour, details["champ"], details.get("avant"))
        _apres_heure(conn, jour, details["champ"])
    if details.get("ligne_creee"):
        ligne = journal_repo.lire(conn, jour)
        vide = (
            ligne is not None
            and all(ligne.get(c) is None for c in journal_repo.COLONNES if c != "sans_sport")
            and not ligne.get("sans_sport")
        )
        if vide and not journal_repo.seances(conn, jour):
            conn.execute("DELETE FROM journal_quotidien WHERE date_entry = ?", (jour,))


# ── Tri par Claude ─────────────────────────────────────────────────────────────

ESSAIS_AUTO = 2  # passages automatiques au plus par bloc ; « Demander à Claude » en ajoute
ESSAIS_MAX = 5


def contexte_ia(conn: sqlite3.Connection) -> dict:
    """Listes données à Claude pour ranger au bon endroit : objectifs, projets, cours."""
    objectifs = conn.execute(
        "SELECT id, titre FROM objectifs WHERE statut NOT IN ('abandonne', 'termine') ORDER BY id DESC"
    ).fetchall()
    projets = ["NLH"] + [
        r[0]
        for r in conn.execute("SELECT titre FROM projets WHERE statut = 'en_cours' ORDER BY id")
    ]
    cours = [
        f"{r[0]} ({r[1]})" if r[1] else r[0]
        for r in conn.execute(
            "SELECT DISTINCT code, intitule FROM cours_ecole WHERE en_cours = 1 ORDER BY code"
        )
    ]
    return {
        "objectifs": [t for _, t in objectifs],
        "objectifs_ids": {analyse.sans_accents(t): oid for oid, t in objectifs},
        "projets": projets,
        "cours": cours,
    }


def _reserver(conn: sqlite3.Connection, jour: str, forcer: bool) -> list[dict]:
    """Blocs du jour à envoyer à Claude (ceux qui ont encore une proposition « À qualifier »),
    comptés comme un essai de plus."""
    limite = ESSAIS_MAX if forcer else ESSAIS_AUTO
    lignes = conn.execute(
        "SELECT b.id, b.texte, b.cree_le FROM note_blocs b WHERE b.date_note = ? "
        "AND b.statut = 'en_attente' "
        "AND b.ia_essais < ? AND EXISTS (SELECT 1 FROM propositions p WHERE p.bloc_id = b.id "
        "AND p.type = 'inconnu' AND p.statut = 'proposee') ORDER BY b.ordre",
        (jour, limite),
    ).fetchall()
    blocs = []
    for bid, texte, cree_le in lignes:
        conn.execute("UPDATE note_blocs SET ia_essais = ia_essais + 1 WHERE id = ?", (bid,))
        compris = [
            r[0]
            for r in conn.execute(
                "SELECT titre FROM propositions WHERE bloc_id = ? AND type != 'inconnu'", (bid,)
            )
        ]
        ecrit = dt.datetime.fromisoformat(cree_le) if cree_le else None
        blocs.append({"id": bid, "texte": texte, "compris": compris, "ecrit": ecrit})
    return blocs


def _appliquer(conn: sqlite3.Connection, jour: str, resultat: dict[int, list[dict]]) -> int:
    """Remplace la proposition « À qualifier » de chaque bloc trié par celles de Claude.
    Renvoie le nombre de propositions créées."""
    deja = {
        _cle(r["type"], r["titre"])
        for r in conn.execute(
            "SELECT p.type, p.titre FROM propositions p JOIN note_blocs b ON b.id = p.bloc_id "
            "WHERE b.date_note = ? AND p.type != 'inconnu'",
            (jour,),
        )
    }
    crees = 0
    for bloc_id, props in resultat.items():
        bloc = conn.execute(
            "SELECT statut FROM note_blocs WHERE id = ? AND date_note = ?", (bloc_id, jour)
        ).fetchone()
        if bloc is None or bloc["statut"] != "en_attente":
            continue  # bloc modifié ou déjà trié pendant que Claude réfléchissait
        conn.execute(
            "DELETE FROM propositions WHERE bloc_id = ? AND type = 'inconnu' AND statut = 'proposee'",
            (bloc_id,),
        )
        conn.execute("UPDATE note_blocs SET statut = 'traite' WHERE id = ?", (bloc_id,))
        for p in props:
            if _cle(p["type"], p["titre"]) in deja:
                continue
            deja.add(_cle(p["type"], p["titre"]))
            conn.execute(
                "INSERT INTO propositions (bloc_id, type, axe, projet, titre, echeance, duree_min, "
                "priorite, fait, genre, objectif_id, heure, heure_fin, details, origine) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'claude')",
                (
                    bloc_id,
                    p["type"],
                    p["axe"],
                    p["projet"],
                    p["titre"],
                    p["echeance"],
                    p["duree_min"],
                    p["priorite"],
                    int(p["fait"]),
                    p["genre"],
                    p["objectif_id"],
                    p["heure"],
                    p["heure_fin"],
                    json.dumps(p["details"], ensure_ascii=False) if p["details"] else None,
                ),
            )
            crees += 1
    return crees


def trier(jour: str, forcer: bool = False) -> str:
    """Fait trier par Claude le texte libre du jour. Renvoie « off » (Claude coupé ou absent),
    « rien » (rien à trier), « fait » ou « echec » (la note reste utilisable à la main).

    Claude est appelé hors transaction : la base n'est pas bloquée pendant qu'il réfléchit."""
    if ia.programme() is None:
        return "off"
    with db_session() as conn:
        blocs = _reserver(conn, jour, forcer)
        contexte = contexte_ia(conn)
    if not blocs:
        return "rien"
    try:
        resultat = ia.trier(dt.date.fromisoformat(jour), blocs, contexte)
    except ia.IAIndisponible:
        return "echec"
    with db_session() as conn:
        _appliquer(conn, jour, resultat)
        retirer_doublons(conn, jour)
    return "fait" if resultat else "echec"
