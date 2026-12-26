"""Ce que Jarvis apprend des habitudes de Tim : des comptes, sans IA.

- **Sessions tenues** (28 derniers jours) : une session du plan est tenue si sa tâche a été cochée le
  jour même, ou si le chrono a tourné pendant la session. Les jours où Tim n'a rien noté ne comptent
  pas : on ne sait pas ce qu'il a fait.
- Le planificateur remplit d'abord les moments de la journée les mieux tenus (`trier_trous`).
- Quand une habitude est nette, Jarvis propose une règle (`proposer`). Elle ne s'applique que si Tim
  l'accepte ; refusée, elle n'est pas reproposée.

En dessous de `MINIMUM` observations, rien n'est conclu.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
import statistics

from src.cerveau import regles

JOURS = 28
MINIMUM = 8  # observations par moment avant de conclure
ECART_NET = 0.3  # différence de taux entre deux moments pour proposer une règle
TAUX_FAIBLE = 0.3
MARGE_CHRONO = 30  # minutes : un chrono lancé un peu avant ou après la session compte

# Clé → (début, fin, en clair), en minutes ; mêmes coupures que les repas du planificateur
MOMENTS = {
    "matin": (0, 12 * 60, "le matin"),
    "apres_midi": (12 * 60, 19 * 60, "l'après-midi"),
    "soir": (19 * 60, 24 * 60, "le soir"),
}


class PropositionIntrouvable(regles.ReglageInvalide):
    pass


def _minutes(heure: str) -> int:
    return int(heure[:2]) * 60 + int(heure[3:5])


def moment(minute: int) -> str:
    return next(m for m, (a, b, _) in MOMENTS.items() if a <= minute < b)


def sessions_tenues(conn: sqlite3.Connection, jour: dt.date) -> dict[str, tuple[int, int]]:
    """{moment : (sessions tenues, sessions prévues)} des 28 jours avant `jour`."""
    debut = (jour - dt.timedelta(days=JOURS)).isoformat()
    chronos: dict[str, list[tuple[int, int]]] = {}
    for r in conn.execute(
        "SELECT date_session, heure_debut, duree_min FROM focus_sessions WHERE date_session >= ?",
        (debut,),
    ):
        a = _minutes(r[1])
        chronos.setdefault(r[0], []).append((a, a + int(r[2] or 0)))
    comptes = {m: [0, 0] for m in MOMENTS}
    for r in conn.execute(
        """SELECT p.date, p.debut, p.fin, t.statut = 'fait'
                  AND date(t.completed_at, 'localtime') = p.date AS cochee
           FROM plan_creneaux p LEFT JOIN taches t ON t.id = p.tache_id
           WHERE p.statut = 'prevu' AND p.date >= ? AND p.date < ? AND (
               EXISTS (SELECT 1 FROM focus_sessions f WHERE f.date_session = p.date)
            OR EXISTS (SELECT 1 FROM notes_jour n WHERE n.date_note = p.date)
            OR EXISTS (SELECT 1 FROM journal_quotidien j WHERE j.date_entry = p.date
                       AND coalesce(j.travail_redige, j.notions, j.lever, j.coucher) IS NOT NULL)
            OR EXISTS (SELECT 1 FROM taches x WHERE x.statut = 'fait'
                       AND date(x.completed_at, 'localtime') = p.date))""",
        (debut, jour.isoformat()),
    ):
        a, b = _minutes(r[1]), _minutes(r[2])
        chrono = any(
            c < b + MARGE_CHRONO and d > a - MARGE_CHRONO and d > c
            for c, d in chronos.get(r[0], [])
        )
        compte = comptes[moment(a)]
        compte[0] += bool(r["cochee"] or chrono)
        compte[1] += 1
    return {m: (tenues, total) for m, (tenues, total) in comptes.items()}


def _taux(comptes: dict[str, tuple[int, int]]) -> dict[str, float]:
    return {m: t / n for m, (t, n) in comptes.items() if n >= MINIMUM}


def trier_trous(
    trous: list[tuple[int, int]], comptes: dict[str, tuple[int, int]]
) -> list[tuple[int, int]]:
    """Trous libres, les moments les mieux tenus d'abord. Ordre de la journée tant que deux moments
    au moins ne sont pas connus."""
    taux = _taux(comptes)
    if len(taux) < 2:
        return trous
    moyenne = sum(taux.values()) / len(taux)
    return sorted(trous, key=lambda t: -taux.get(moment(t[0]), moyenne))


def phrases(comptes: dict[str, tuple[int, int]]) -> list[str]:
    """« L'après-midi, tu tiens 9 sessions sur 12. », les moments les mieux tenus d'abord."""
    taux = _taux(comptes)
    return [
        f"{MOMENTS[m][2].capitalize()}, tu tiens {comptes[m][0]} session{'s' if comptes[m][0] > 1 else ''} sur {comptes[m][1]}."
        for m in sorted(taux, key=lambda m: -taux[m])
    ]


def _candidates(conn: sqlite3.Connection, jour: dt.date) -> list[tuple[str, str, str]]:
    """(règle, valeur, raison) que les habitudes suggèrent."""
    comptes = sessions_tenues(conn, jour)
    taux = _taux(comptes)
    out = []
    for cle, valeur, m in (("debut_plan", "12:00", "matin"), ("fin_plan", "19:00", "soir")):
        if m not in taux or taux[m] >= TAUX_FAIBLE or max(taux.values()) - taux[m] < ECART_NET:
            continue
        actuel = regles.reglage(conn, cle)
        if (actuel < valeur) if cle == "debut_plan" else (actuel > valeur):
            out.append((cle, valeur, " ".join(reversed(phrases(comptes)))))
    durees = [
        r[0]
        for r in conn.execute(
            "SELECT duree_min FROM focus_sessions WHERE duree_min >= 10 AND date_session >= ?",
            ((jour - dt.timedelta(days=JOURS)).isoformat(),),
        )
    ]
    if len(durees) >= MINIMUM:
        mediane = statistics.median(durees)
        voulu = max(30, -(-int(mediane) // 15) * 15)
        if voulu * 1.5 <= int(regles.reglage(conn, "session_max")):
            out.append(
                (
                    "session_max",
                    str(voulu),
                    f"La moitié de tes {len(durees)} derniers chronos durent {round(mediane)} min ou moins.",
                )
            )
    return out


def proposer(conn: sqlite3.Connection, jour: dt.date) -> int:
    """Enregistre les règles suggérées, une seule fois chacune ; renvoie le nombre de nouvelles."""
    nouvelles = 0
    for cle, valeur, raison in _candidates(conn, jour):
        if conn.execute(
            "SELECT 1 FROM regles_proposees WHERE cle = ? AND statut = 'proposee'", (cle,)
        ).fetchone():
            continue  # une à la fois par règle
        nouvelles += conn.execute(
            "INSERT INTO regles_proposees (cle, valeur, raison, cree_le) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(cle, valeur) DO NOTHING",
            (cle, valeur, raison, jour.isoformat()),
        ).rowcount
    return nouvelles


def proposees(conn: sqlite3.Connection) -> list[dict]:
    """Règles en attente de l'accord de Tim."""
    return [
        {
            "id": r["id"],
            "regle": regles.en_clair(r["cle"], r["valeur"]),
            "actuelle": regles.en_clair(r["cle"], regles.reglage(conn, r["cle"])),
            "raison": r["raison"],
        }
        for r in conn.execute(
            "SELECT * FROM regles_proposees WHERE statut = 'proposee' ORDER BY id"
        )
    ]


def decider(conn: sqlite3.Connection, proposition_id: int, accepter: bool) -> str:
    """Applique ou écarte une règle proposée ; la renvoie en clair."""
    r = conn.execute(
        "SELECT * FROM regles_proposees WHERE id = ? AND statut = 'proposee'", (proposition_id,)
    ).fetchone()
    if r is None:
        raise PropositionIntrouvable("Règle proposée introuvable.")
    if accepter:
        regles.regler(conn, r["cle"], r["valeur"])
    conn.execute(
        "UPDATE regles_proposees SET statut = ? WHERE id = ?",
        ("acceptee" if accepter else "refusee", proposition_id),
    )
    return regles.en_clair(r["cle"], r["valeur"])
