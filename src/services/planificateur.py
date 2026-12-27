"""Planificateur : place les tâches ouvertes dans les créneaux libres d'une journée.

Inspiré du « scheduler » de second-brain (jonathan-is-working) : on part des heures de travail
(8 h – 22 h, sans les repas ; début réglable, règle R-MATIN), on enlève les rendez-vous (agenda Radicale et table `rendez_vous`)
et les tâches déjà à heure fixe, puis on remplit les trous avec des sessions de travail, les
tâches les plus urgentes d'abord :

1. en retard ou à rendre aujourd'hui, 2. dans les 3 jours, 3. dans les 14 jours, 4. plus tard,
5. sans échéance ; à urgence égale, la priorité (1 avant 3), puis l'échéance, puis l'ancienneté.

Durée d'une tâche : celle écrite dans le titre (« (1 h 30) », « ~2h ») ou dans la description
(« durée estimée : 90 min », posée par la note du jour), sinon 30 min. Une tâche longue peut être
coupée en plusieurs sessions (25 min au moins chacune, 2 h au plus d'affilée) ; 10 min de battement
entre deux sessions et autour des rendez-vous (20 min de trajet autour d'un kiné, d'un médecin…,
règle R-TRAJET). Les examens ne sont pas placés : leur heure, lue au besoin dans le titre, bloque le
plan, et les révisions de l'UV passent avant (`examens.py`).

Un rendez-vous ajouté après coup qui chevauche une session à venir fait refaire le plan (règle
R-CONFLIT, `en_conflit`, vérifiée par src/services/journee.py et à la validation d'une note).

Les moments de la journée les mieux tenus sont remplis d'abord (`habitudes.py`), et les heures et la
durée des sessions suivent les règles que Tim a choisies (`regles.py`, REGLAGES).

Une révision n'est jamais placée après le couvre-feu (20 h 30, réglable ; règle R-COUVRE-FEU).

Un jour d'examen, une révision de cette UV qui n'a pas trouvé de place peut commencer dès 8 h
(`MATIN_EXAMEN`), même si le plan commence plus tard.

Refaire le plan remplace les sessions à venir du jour ; celles déjà commencées restent. Une
session retirée par Tim empêche de replacer sa tâche ce jour-là. Les sessions vont dans l'agenda
« Agenda » (app Calendrier) à l'échange suivant (`synchroniser_plan`).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass

from src.cerveau import regles
from src.cerveau.analyse import _DUREES
from src.services import examens, habitudes

PAUSES = ((dt.time(12, 0), dt.time(13, 0)), (dt.time(19, 0), dt.time(20, 0)))
BATTEMENT = 10  # minutes, entre deux sessions et autour d'un rendez-vous
SESSION_MIN = 25
SESSION_MAX = 120
DUREE_DEFAUT = 30
DUREE_MAX_JOUR = 240  # une tâche ne prend pas plus de 4 h d'une journée
MATIN_EXAMEN = 8 * 60
PREFIXE_UID = "jarvis-plan-"

_DUREE_DESCRIPTION = re.compile(r"durée estimée\s*:\s*(\d+)\s*min", re.I)
# Durées sans ambiguïté seulement : « ~2h », « (1h30) », « 45 min ». « 9h30 » seul est une heure
# (« 9h30 kiné demain »), pas une durée.
_DUREES_SURES = (_DUREES[0], _DUREES[1], _DUREES[3])
# « AI03 · Fiche… (1 h 30) » : séances de révision (src/services/revisions.py)
_DUREE_REVISION = re.compile(r"\((?:(\d+)\s*h\s*(\d{2})?|(\d+)\s*min)\)\s*$")

Intervalle = tuple[int, int]  # minutes depuis minuit, fin exclue


@dataclass
class Session:
    tache_id: int
    titre: str
    debut: int
    fin: int


def _min(h: dt.time | str) -> int:
    if isinstance(h, str):
        h = dt.time.fromisoformat(h[:5])
    return h.hour * 60 + h.minute


def _hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def duree_tache(tache: dict) -> int:
    """Minutes prévues pour une tâche (voir l'en-tête du module), 4 h au plus."""
    return min(_duree_lue(tache) or DUREE_DEFAUT, DUREE_MAX_JOUR)


def _duree_lue(tache: dict) -> int | None:
    titre = tache.get("titre") or ""
    m = _DUREE_REVISION.search(titre)
    if m:
        return int(m.group(3)) if m.group(3) else int(m.group(1)) * 60 + int(m.group(2) or 0)
    for motif in _DUREES_SURES:
        if m := motif.search(titre):
            heures, minutes, seules = m.group(1), m.group(2), m.group(3)
            return int(seules) if seules else int(heures or 0) * 60 + int(minutes or 0) or None
    m = _DUREE_DESCRIPTION.search(tache.get("description") or "")
    return int(m.group(1)) if m else None


def urgence(tache: dict, jour: dt.date) -> tuple:
    """Clé de tri : la plus petite passe en premier."""
    echeance = (tache.get("date_echeance") or "")[:10]
    if not echeance:
        palier = 4
    else:
        reste = (dt.date.fromisoformat(echeance) - jour).days
        palier = 0 if reste <= 0 else 1 if reste <= 3 else 2 if reste <= 14 else 3
    return (palier, tache.get("priorite") or 3, echeance or "9999", tache["id"])


def libres(debut: int, fin: int, occupes: list[Intervalle]) -> list[Intervalle]:
    """Trous de [debut, fin[ hors des repas et des intervalles occupés (élargis du battement),
    d'au moins SESSION_MIN minutes."""
    bloques = sorted(
        [(a - BATTEMENT, b + BATTEMENT) for a, b in occupes]
        + [(_min(p), _min(q)) for p, q in PAUSES]
    )
    trous, curseur = [], debut
    for a, b in bloques:
        if a > curseur:
            trous.append((curseur, min(a, fin)))
        curseur = max(curseur, b)
    if curseur < fin:
        trous.append((curseur, fin))
    return [(a, b) for a, b in trous if b - a >= SESSION_MIN]


def placer(
    taches: list[dict],
    trous: list[Intervalle],
    jour: dt.date,
    deja: dict[int, int] | None = None,
    session_max: int = SESSION_MAX,
) -> list[Session]:
    """Remplit les trous dans l'ordre avec les tâches triées par urgence (d'abord les révisions d'une
    UV dont l'examen est ce jour-là, `examen`) : une session dure au plus
    `session_max`, et au moins SESSION_MIN (sauf s'il reste moins que ça de la tâche). Une coupure
    laisse toujours au moins SESSION_MIN : 1 h dans un trou de 50 min devient 35 min puis 25 min.
    Une tâche avec `avant` (minute de la journée) n'est pas placée au-delà.
    `deja` : minutes déjà prévues par tâche (sessions gardées), retirées de ce qu'il reste à placer."""
    deja = deja or {}
    reste = {t["id"]: max(0, duree_tache(t) - deja.get(t["id"], 0)) for t in taches}
    file = sorted(taches, key=lambda t: (not t.get("examen"), urgence(t, jour)))
    sessions: list[Session] = []
    for a, b in trous:
        curseur = a
        for t in file:
            while reste[t["id"]] > 0:
                total = reste[t["id"]]
                voulu = min(total, session_max, min(b, t.get("avant") or b) - curseur)
                if 0 < total - voulu < SESSION_MIN:  # pas de reliquat trop court
                    voulu = total - SESSION_MIN
                if voulu < min(total, SESSION_MIN):
                    break
                sessions.append(Session(t["id"], t["titre"], curseur, curseur + voulu))
                reste[t["id"]] -= voulu
                curseur += voulu + BATTEMENT
    return sorted(sessions, key=lambda s: s.debut)


# ─── Base ─────────────────────────────────────────────────────────────────────


def taches_a_placer(conn: sqlite3.Connection, jour: dt.date) -> list[dict]:
    """Tâches ouvertes, sans heure fixe, commencées (ou sans début), hors examens et hors tâches
    retirées du plan ce jour-là. Une révision porte `avant`, la minute à ne pas dépasser : le
    couvre-feu, ou le début de l'examen de cette UV (`examen` : il a lieu ce jour-là)."""
    couvre_feu = _min(regles.reglage(conn, "couvre_feu"))
    du_jour = [e for e in _examens(conn, jour) if e.debut is not None]
    lignes = conn.execute(
        """SELECT id, titre, description, priorite, date_echeance,
                  (SELECT coalesce(uv, '') FROM revisions_taches WHERE tache_id = taches.id) AS uv
           FROM taches
           WHERE statut IN ('todo', 'en_cours') AND heure_debut IS NULL
             AND coalesce(genre, '') != 'examen'
             AND (date_debut IS NULL OR substr(date_debut, 1, 10) <= :jour)
             AND id NOT IN (SELECT tache_id FROM plan_creneaux WHERE date = :jour AND statut = 'retire')""",
        {"jour": jour.isoformat()},
    )

    taches = []
    for r in lignes:
        debuts = [e.debut - BATTEMENT for e in du_jour if r["uv"] and e.concerne(r["uv"])]
        avant = None if r["uv"] is None else min([couvre_feu, *debuts])
        taches.append({**dict(r), "avant": avant, "examen": bool(debuts)})
    return taches


def _examens(conn: sqlite3.Connection, jour: dt.date) -> list[examens.Examen]:
    return [e for e in examens.a_venir(conn, jour) if e.date == jour.isoformat()]


def occupations(
    conn: sqlite3.Connection, jour: dt.date, evenements: list[dict], trajet: bool = True
) -> list[Intervalle]:
    """Rendez-vous de l'agenda (hors sessions du plan), de la table `rendez_vous`, tâches à heure
    fixe et examens de ce jour-là. Les journées entières ne bloquent rien. Un rendez-vous à l'extérieur (kiné,
    médecin…) garde du temps de trajet avant et après (règle R-TRAJET), sauf `trajet=False`."""
    iso = jour.isoformat()
    occupes: list[Intervalle] = []

    def ajouter(a: int, b: int, titre: str | None) -> None:
        m = regles.marge(titre) if trajet else 0
        occupes.append((max(0, a - m), min(24 * 60, max(a, b) + m)))

    for e in evenements:
        if e.get("journee") or (e.get("uid") or "").startswith(PREFIXE_UID):
            continue
        a = 0 if e["debut"][:10] < iso else _min(e["debut"][11:16])
        b = 24 * 60 if e["fin"][:10] > iso else _min(e["fin"][11:16])
        ajouter(a, b, e.get("titre"))
    for r in conn.execute(
        "SELECT heure_debut, heure_fin, titre FROM rendez_vous WHERE date = ? AND heure_debut IS NOT NULL",
        (iso,),
    ):
        a = _min(r[0])
        ajouter(a, _min(r[1]) if r[1] else a + regles.DUREE_RDV_DEFAUT, r[2])
    for r in conn.execute(
        """SELECT heure_debut, heure_fin, titre FROM taches WHERE heure_debut IS NOT NULL
           AND statut IN ('todo', 'en_cours')
           AND coalesce(substr(date_debut, 1, 10), substr(date_echeance, 1, 10)) = ?""",
        (iso,),
    ):
        a = _min(r[0])
        ajouter(a, _min(r[1]) if r[1] else a + regles.DUREE_RDV_DEFAUT, r[2])
    for e in _examens(conn, jour):
        if e.debut is not None:
            ajouter(e.debut, e.fin, e.texte)
    return occupes


def en_conflit(
    conn: sqlite3.Connection, jour: dt.date, maintenant: dt.datetime, evenements: list[dict]
) -> bool:
    """Une session à venir du plan chevauche-t-elle un rendez-vous ? (règle R-CONFLIT : le plan est
    alors refait). Le temps de trajet ne compte pas ici : seul un vrai chevauchement refait le plan."""
    if jour < maintenant.date():
        return False
    apres = maintenant.hour * 60 + maintenant.minute if jour == maintenant.date() else 0
    sessions = [
        (_min(r[0]), _min(r[1]))
        for r in conn.execute(
            "SELECT debut, fin FROM plan_creneaux WHERE date = ? AND statut = 'prevu'",
            (jour.isoformat(),),
        )
    ]
    occupes = occupations(conn, jour, evenements, trajet=False)
    return any(a < d and c < b for a, b in sessions if b > apres for c, d in occupes)


def plan(conn: sqlite3.Connection, jour: dt.date) -> list[dict]:
    """Sessions prévues du jour, avec l'état de leur tâche."""
    lignes = conn.execute(
        """SELECT p.id, p.tache_id, p.date, p.debut, p.fin, p.titre,
                  coalesce(t.statut, 'annule') AS statut_tache, coalesce(t.priorite, 3) AS priorite
           FROM plan_creneaux p LEFT JOIN taches t ON t.id = p.tache_id
           WHERE p.date = ? AND p.statut = 'prevu' ORDER BY p.debut, p.id""",
        (jour.isoformat(),),
    )
    return [dict(r) for r in lignes]


def planifier(
    conn: sqlite3.Connection, jour: dt.date, maintenant: dt.datetime, evenements: list[dict]
) -> list[dict]:
    """Refait le plan du jour (`maintenant` : heure locale naïve) et le renvoie. Les sessions déjà
    commencées sont gardées ; les autres sont remplacées."""
    iso = jour.isoformat()
    debut = _min(regles.reglage(conn, "debut_plan"))
    passe = 0  # les sessions commencées avant cette minute restent
    if jour == maintenant.date():
        passe = -(-(maintenant.hour * 60 + maintenant.minute) // 15) * 15
        debut = max(debut, passe)
    elif jour < maintenant.date():
        return plan(conn, jour)
    gardees: list[Intervalle] = []
    deja: dict[int, int] = {}  # une session gardée compte pour sa tâche : elle n'est pas replacée
    for r in conn.execute(
        "SELECT tache_id, debut, fin FROM plan_creneaux WHERE date = ? AND statut = 'prevu' AND debut < ?",
        (iso, _hhmm(passe)),
    ):
        a, b = _min(r["debut"]), _min(r["fin"])
        gardees.append((a, b))
        deja[r["tache_id"]] = deja.get(r["tache_id"], 0) + b - a
    conn.execute(
        "UPDATE plan_creneaux SET statut = 'efface' WHERE date = ? AND statut = 'prevu' AND debut >= ?",
        (iso, _hhmm(passe)),
    )
    occupes = [*occupations(conn, jour, evenements), *gardees]
    trous = libres(debut, _min(regles.reglage(conn, "fin_plan")), occupes)
    trous = habitudes.trier_trous(trous, habitudes.sessions_tenues(conn, jour))
    session_max = int(regles.reglage(conn, "session_max"))
    taches = taches_a_placer(conn, jour)
    sessions = placer(taches, trous, jour, deja, session_max)
    if du_matin := [t for t in taches if t["examen"]]:
        for s in sessions:
            deja[s.tache_id] = deja.get(s.tache_id, 0) + s.fin - s.debut
        matin = libres(max(MATIN_EXAMEN, passe), debut, occupes)
        sessions = placer(du_matin, matin, jour, deja, session_max) + sessions
    for s in sessions:
        conn.execute(
            "INSERT INTO plan_creneaux (tache_id, date, debut, fin, titre) VALUES (?, ?, ?, ?, ?)",
            (s.tache_id, iso, _hhmm(s.debut), _hhmm(s.fin), s.titre[:200]),
        )
    return plan(conn, jour)


def retirer(conn: sqlite3.Connection, creneau_id: int) -> bool:
    """Retire une session : sa tâche n'est plus placée ce jour-là. False si elle n'existe pas."""
    cur = conn.execute(
        "UPDATE plan_creneaux SET statut = 'retire' WHERE id = ? AND statut = 'prevu'",
        (creneau_id,),
    )
    return cur.rowcount > 0


# ─── Calendrier (agenda Radicale) ─────────────────────────────────────────────


def _empreinte(r: dict) -> str:
    cle = "\x1f".join(str(r[k]) for k in ("titre", "date", "debut", "fin"))
    return hashlib.sha256(cle.encode()).hexdigest()


def synchroniser_plan(
    conn: sqlite3.Connection, depot, maintenant: dt.datetime | None = None
) -> Counter:
    """Sessions du plan → agenda, dans un seul sens : envoyées, mises à jour, retirées."""
    from src.services.agenda import vers_vevent  # agenda importe ce module

    maintenant = maintenant or dt.datetime.now(dt.UTC)
    bilan: Counter = Counter()
    for r in [
        dict(x)
        for x in conn.execute(
            "SELECT * FROM plan_creneaux WHERE href IS NOT NULL AND statut != 'prevu'"
        )
    ]:
        depot.supprimer(r["href"])
        if r["statut"] == "efface":
            conn.execute("DELETE FROM plan_creneaux WHERE id = ?", (r["id"],))
        else:
            conn.execute(
                "UPDATE plan_creneaux SET href = NULL, etag = NULL, empreinte = NULL WHERE id = ?",
                (r["id"],),
            )
        bilan["plan_retires"] += 1
    conn.execute("DELETE FROM plan_creneaux WHERE statut = 'efface' AND href IS NULL")
    for r in [dict(x) for x in conn.execute("SELECT * FROM plan_creneaux WHERE statut = 'prevu'")]:
        empreinte = _empreinte(r)
        if r["href"] and r["empreinte"] == empreinte:
            continue
        href = r["href"] or f"{PREFIXE_UID}{r['id']}.ics"
        evenement = {
            "titre": f"▸ {r['titre']}",
            "date": r["date"],
            "heure_debut": r["debut"],
            "heure_fin": r["fin"],
            "description": "Session placée par le planificateur de Jarvis.",
        }
        etag = depot.ecrire(
            href, vers_vevent(f"{PREFIXE_UID}{r['id']}@jarvis", evenement, maintenant)
        )
        conn.execute(
            "UPDATE plan_creneaux SET href = ?, etag = ?, empreinte = ? WHERE id = ?",
            (href, etag, empreinte, r["id"]),
        )
        bilan["plan_envoyes" if not r["href"] else "plan_modifies"] += 1
    return bilan
