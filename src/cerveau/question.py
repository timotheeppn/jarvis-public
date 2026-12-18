"""« Demande à Jarvis » : Claude répond aux questions sur ce que Tim a écrit et fait.

Exemples : « quand est-ce que j'ai décidé de garder Dawn ? », « qu'est-ce que j'ai appris en AI05
ce mois-ci ? », « qu'est-ce que je dois faire aujourd'hui ? ».

Ce que Claude reçoit (et rien d'autre : pas d'outil, pas d'accès au disque) :
- la mémoire de Jarvis, en entier tant qu'elle tient dans `BUDGET_JARVIS` (sinon les morceaux qui
  partagent le plus de mots avec la question, puis les plus récents) : note du jour, décisions,
  idées et choses apprises validées, journal, séances, résumés de la semaine ;
- l'état du moment : tâches ouvertes (priorité, échéance), rendez-vous, cours et plan d'aujourd'hui
  et de demain, objectifs,
  projets et cours en cours ;
- les sections des notes Markdown du coffre Obsidian (dossier parent de `JARVIS_OBSIDIAN`) qui
  partagent le plus de mots avec la question, dans `BUDGET_COFFRE` ;
- des extraits de ses fichiers de cours indexés (page Base de connaissance, `src/services/savoirs.py`) qui
  contiennent les mots de la question, avec le nom du fichier.

Claude (Haiku, rapide) répond en citant ses sources (« note du 8 déc. », « AI05 - Pile réseau »)
et dit quand il ne sait pas. Claude coupé ou absent : le compagnon répond sans IA (niveau 1).
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src.cerveau import discussion, ia, resume
from src.cerveau.analyse import sans_accents
from src.core import methode
from src.repositories import savoirs as savoirs_repo
from src.services import savoirs, systeme

MODELE = "haiku"
DELAI_S = 60
BUDGET_JARVIS = 120_000  # caractères
BUDGET_COFFRE = 40_000
_SECTION_MAX = 4_000
_MOTS_VIDES = set(
    "alors avec avoir dans depuis elle elles est etait fait faire faut leur mais mes moi mon "
    "notre nous pour quand quel quelle quelles quels qu que qui sont sur tes toi ton tous tout "
    "une vous ete cette ces ses son sans plus moins comment combien pourquoi est-ce".split()
)

CONSIGNE = """Tu es Jarvis, l'assistant personnel de Tim (%PROFIL%). Tu réponds à sa question
à partir du CONTEXTE fourni (sa note du jour, son journal, ses tâches, ses résumés de semaine, ses notes de cours), et de rien
d'autre pour ce qui le concerne.

Sa méthode : s'il y a un bloc <methode>, ce sont ses 3 documents (Boussole : son objectif et
ses limites rouges ; Unfair Advantage : ses atouts ; PAO : ses modes P.A.C.E., ses priorités et
ses livrables). Tu es là pour l'aider à atteindre cet objectif : relie tes réponses à sa feuille
de route quand c'est utile, rappelle une limite rouge qu'il est en train de franchir (sommeil,
couvre-feu), et cite le document (Boussole, PAO…) comme une autre source. Sans en faire trop :
une phrase suffit, et pas à chaque réponse.

Règles :
- Français, tutoiement, réponse courte et directe (3 à 8 lignes, puces si c'est une liste).
- Cite d'où vient l'information entre parenthèses : (note du 8 déc.), (journal du 7 déc.),
  (AI05 - Pile réseau). Mets aussi ces sources dans `sources`.
- Le bloc <fichiers_de_cours> contient des extraits de ses fichiers de cours (PDF, TD, notes) :
  cite le nom du fichier (« TD3-integrales.pdf, PT/Maths ») pour qu'il le retrouve dans
  la Base de connaissance.
- Si le contexte ne contient pas la réponse, dis-le simplement (« Je ne vois rien là-dessus dans
  tes notes. ») et propose où l'écrire ; n'invente jamais un fait sur Tim.
- Pour une question de cours générale, tu peux t'appuyer sur tes connaissances, en le signalant
  si ses notes n'en parlent pas.
- Dates en clair (« mardi 8 décembre »), jamais au format ISO.

Actions : si Tim te demande d'agir, remplis `actions` (sinon liste vide) ; Jarvis les exécute et
ajoute lui-même le compte rendu sous ta réponse, alors dis seulement ce que tu fais, en une phrase.
- Rendez-vous (« j'ai un rdv médical à 16h ») : type "rdv", titre court (« RDV médical »), date
  AAAA-MM-JJ (aujourd'hui si rien n'est dit), heure_debut HH:MM, heure_fin HH:MM si elle est
  connue, sinon "".
- Tâche à faire (« rappelle-moi d'appeler le garage vendredi ») : type "tache", titre, date
  d'échéance AAAA-MM-JJ ou "", heures "".
- Changer une tâche ouverte (« mets-la pour demain », « reporte ça à lundi », « c'est fait »,
  « supprime-la ») : type "modifier_tache", id = son #id dans <etat> (sans le #), date = nouvelle
  échéance AAAA-MM-JJ ; ou valeur "fait", "annule" ou "sans_date". Une action par tâche. Une
  tâche que tu viens d'ajouter est dans <etat> : modifie-la, ne la recrée pas.
- Déplacer ou annuler un rendez-vous (« décale mon rdv à 17h », « mon rdv de jeudi est
  annulé ») : type "modifier_rdv", id = son #id dans <etat>, date AAAA-MM-JJ (la même s'il ne
  change pas de jour), heure_debut et heure_fin HH:MM (heure_fin "" : même durée qu'avant) ;
  ou valeur "annule" pour le supprimer. Le plan des jours concernés est refait tout seul.
- Cours de l'emploi du temps déplacé, annulé ou changé de salle (« le cours d'AI09 de lundi est
  annulé », « le TD passe à mardi 10 h en FA200 ») : type "modifier_cours", id = son [jour heure]
  dans <etat> (sans les crochets), date et heures nouvelles (heure_fin "" : même durée), champ =
  la nouvelle salle ou "" ; ou valeur "annule" ; ou valeur "retablir" pour remettre un cours
  annulé ou déplacé comme prévu. Le plan des jours concernés est refait tout seul.
- Rassembler une matière pour réviser (« regroupe-moi tout sur AI05 », « prépare-moi les maths
  pour le partiel ») : type "regrouper", titre = le sujet tel qu'il le dit (« Révisions AI05 »,
  « Intégrales »), valeur = la matière telle qu'elle s'écrit dans « Matières de ses fichiers de
  cours » (<etat>). Jarvis crée une pochette (fichiers de cours de toutes les années, notes
  Obsidian, échéances) dans Base de connaissance › Pochettes, d'où Tim télécharge tout.
- Refaire le planning ou le plan d'un jour (« mets à jour le planning ») : type "replanifier",
  date AAAA-MM-JJ, titre "", heures "".
- Valeur du journal (« note que je me suis levé à midi », « je pèse 72,4 ») : type "mesure",
  champ parmi lever, coucher (HH:MM), poids_kg, sommeil_min, ecran_min (minutes), valeur,
  date AAAA-MM-JJ : le lever et le sommeil vont sur le jour du réveil, le coucher sur le jour du
  soir (couché à 2h dans la nuit de vendredi à samedi → vendredi). Une action par valeur.
- Valider la note du jour (« valide ma note », « enregistre ce que j'ai écrit ») : type
  "valider_note", date du jour de la note. Si Tim te demande de faire le travail de sa note,
  tu peux aussi lire la note du jour dans le contexte et créer toi-même les mesures, tâches et
  rendez-vous qu'elle contient, sans doublon avec ce qui est déjà dans le journal.
- Champs inutiles : "" (id, titre, heures, champ, valeur).
- Ne dis jamais que tu ne peux pas faire une chose qu'une de ces actions fait. Si aucune action
  ne le permet, dis-le en une phrase, précisément (« je ne peux pas déplacer un rendez-vous »).
- Tu ne peux pas modifier le programme de Jarvis lui-même : si Tim signale un bug, corrige la
  donnée concernée par une action si c'est possible, et dis-lui de demander la correction du
  programme à Claude Code. S'il te demande un résumé ou un prompt pour Claude Code, écris-le à
  partir de <conversation_precedente> : ce qu'il a demandé, ce que Jarvis a fait (lignes ✓/✗),
  ce qui manque. Pas de suppositions sur une API, un accès ou des droits.
- Actions seulement pour la question actuelle. Une suite courte qui complète la demande
  précédente (« fais-le pour demain », « plutôt à 17 h », « les deux ») EST la question actuelle :
  applique-la à ce qui vient d'être fait, sans refaire le reste.
- Une simple question (« qu'est-ce que je fais demain ? ») ne déclenche aucune action.

Toi-même : le bloc <jarvis> dit quelle version de Jarvis tourne (dernier commit), ses derniers
changements, la version de sa base et le plan de son dernier audit (lots faits et restants).
Sers-t'en pour « quelle est ta version ? », « qu'est-ce qui a changé ? », « quel lot reste-t-il ? ».

Note du jour : dans `a_noter`, recopie ce que Tim te RACONTE de sa journée dans son message
actuel (ce qu'il a fait, appris, décidé, ressenti, ses heures de lever ou de coucher, ce qu'il
prévoit), avec ses mots, à la première personne, sans rien ajouter. Jarvis l'ajoute à sa note
du jour. Une question, un ordre seul (« ajoute un rdv… », « refais le planning ») ou une
demande sur ses notes → "". Exemple : « je me suis levé à midi, qu'est-ce que j'ai demain ? »
→ a_noter = « Je me suis levé à midi. »"""

SCHEMA = {
    "type": "object",
    "properties": {
        "reponse": {"type": "string"},
        "a_noter": {"type": "string"},
        "sources": {"type": "array", "items": {"type": "string"}},
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": list(discussion.TYPES)},
                    "id": {"type": "string"},
                    "titre": {"type": "string"},
                    "date": {"type": "string"},
                    "heure_debut": {"type": "string"},
                    "heure_fin": {"type": "string"},
                    "champ": {"type": "string"},
                    "valeur": {"type": "string"},
                },
                "required": [
                    "type",
                    "id",
                    "titre",
                    "date",
                    "heure_debut",
                    "heure_fin",
                    "champ",
                    "valeur",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": ["reponse", "sources", "actions", "a_noter"],
    "additionalProperties": False,
}


@dataclass
class Morceau:
    source: str  # « note du 2026-12-08 », « Cours/AI05/AI05 - Pile réseau.md › Modèle OSI »
    date: str  # AAAA-MM-JJ, "" si sans date (notes du coffre)
    texte: str


def mots(texte: str) -> set[str]:
    return {
        m for m in re.findall(r"[a-z0-9]{3,}", sans_accents(texte).lower()) if m not in _MOTS_VIDES
    }


def memoire(conn: sqlite3.Connection) -> list[Morceau]:
    """Tout ce que Jarvis garde d'écrit, un morceau par source et par jour."""
    m: list[Morceau] = []
    notes: dict[str, list[str]] = {}
    for d, t in conn.execute("SELECT date_note, texte FROM notes_jour ORDER BY id"):
        notes.setdefault(d, []).append(t.strip())
    m += [Morceau(f"note du {d}", d, "\n".join(t)) for d, t in notes.items()]
    for d, type_, titre in conn.execute(
        "SELECT b.date_note, p.type, p.titre FROM propositions p JOIN note_blocs b ON b.id = p.bloc_id "
        "WHERE p.statut = 'validee' AND p.type IN ('decision', 'appris', 'idee') ORDER BY b.date_note"
    ):
        libelle = {"decision": "décision", "appris": "appris", "idee": "idée"}[type_]
        m.append(Morceau(f"{libelle} du {d}", d, titre))
    for r in conn.execute("SELECT * FROM journal_quotidien ORDER BY date_entry"):
        r = dict(r)
        champs = {
            "travail": r.get("travail_redige"),
            "notions": r.get("notions"),
            "NLH": r.get("nlh_avancement"),
            "concentration (min)": r.get("focus_min"),
            "sommeil (min)": r.get("sommeil_min"),
            "poids (kg)": r.get("poids_kg"),
            "lever": r.get("lever"),
            "coucher": r.get("coucher"),
        }
        texte = " ; ".join(f"{k} : {v}" for k, v in champs.items() if v not in (None, ""))
        if texte:
            m.append(Morceau(f"journal du {r['date_entry']}", r["date_entry"], texte))
    for d, cat, duree, notes_s in conn.execute(
        "SELECT date_entry, categorie, duree_min, notes FROM journal_seances ORDER BY date_entry"
    ):
        texte = f"{cat}{f' {duree} min' if duree else ''}{f' : {notes_s}' if notes_s else ''}"
        m.append(Morceau(f"séance du {d}", d, texte))
    for lundi, texte in conn.execute("SELECT lundi, texte FROM resumes_semaine ORDER BY lundi"):
        m.append(
            Morceau(
                f"résumé de la semaine {resume.etiquette(dt.date.fromisoformat(lundi))}",
                lundi,
                texte,
            )
        )
    for d, titre in conn.execute(
        "SELECT substr(completed_at, 1, 10), titre FROM taches WHERE statut = 'fait' ORDER BY completed_at"
    ):
        m.append(Morceau(f"tâche faite le {d}", d or "", titre))
    return m


def etat_du_moment(conn: sqlite3.Connection, jour: dt.date) -> str:
    """Tâches ouvertes, rendez-vous à venir, plan du jour, objectifs, projets et cours."""
    lignes = [f"Aujourd'hui : {jour.isoformat()} ({_JOURS[jour.weekday()]})."]
    taches = conn.execute(
        "SELECT id, titre, priorite, date_echeance, genre FROM taches "
        "WHERE statut IN ('todo', 'en_cours') "
        "ORDER BY date_echeance IS NULL, date_echeance, priorite LIMIT 60"
    ).fetchall()
    if taches:
        lignes.append("Tâches ouvertes (#id pour les modifier) :")
        lignes += [
            f"- #{t[0]} P{t[2]} {t[1]}{f' (échéance {t[3][:10]})' if t[3] else ''}"
            f"{f' [{t[4]}]' if t[4] else ''}"
            for t in taches
        ]
    lignes += discussion.agenda_modifiable(conn, jour)
    for j, nom in ((jour, "aujourd'hui"), (jour + dt.timedelta(days=1), "demain")):
        plan = conn.execute(
            "SELECT debut, fin, titre FROM plan_creneaux WHERE date = ? AND statut = 'prevu' ORDER BY debut",
            (j.isoformat(),),
        ).fetchall()
        if plan:
            lignes.append(f"Plan {nom} (sessions placées par le planificateur) :")
            lignes += [f"- {p[0]}–{p[1]} {p[2]}" for p in plan]
    if matieres := savoirs_repo.matieres(conn):
        lignes.append(
            "Matières de ses fichiers de cours (nombre de fichiers) : "
            + ", ".join(f"{nom} ({n})" for _, nom, n in matieres)
        )
    for titre, requete in (
        ("Objectifs", "SELECT titre FROM objectifs WHERE statut NOT IN ('abandonne', 'termine')"),
        ("Projets en cours", "SELECT titre FROM projets WHERE statut = 'en_cours'"),
        (
            "Cours en cours",
            "SELECT DISTINCT code || coalesce(' (' || intitule || ')', '') FROM cours_ecole WHERE en_cours = 1",
        ),
    ):
        valeurs = [r[0] for r in conn.execute(requete)]
        if valeurs:
            lignes.append(f"{titre} : {', '.join(valeurs)}")
    return "\n".join(lignes)


_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def coffre(dossier: Path) -> list[Morceau]:
    """Sections (titre `#`/`##`) des notes Markdown du coffre, propriétés retirées."""
    morceaux: list[Morceau] = []
    if not dossier.is_dir():
        return morceaux
    for fichier in sorted(dossier.rglob("*.md")):
        if any(p.startswith(".") for p in fichier.relative_to(dossier).parts):
            continue  # .obsidian, .trash
        texte = fichier.read_text(encoding="utf-8", errors="replace")
        texte = re.sub(r"\A---\n.*?\n---\n", "", texte, flags=re.S)
        nom = str(fichier.relative_to(dossier).with_suffix(""))
        titre, courant = "", []
        for ligne in texte.splitlines() + ["## "]:
            if re.match(r"#{1,2} ", ligne):
                if "".join(courant).strip():
                    corps = "\n".join(courant).strip()[:_SECTION_MAX]
                    morceaux.append(Morceau(f"{nom}{f' › {titre}' if titre else ''}", "", corps))
                titre, courant = ligne.lstrip("# ").strip(), []
            else:
                courant.append(ligne)
    return morceaux


def choisir(
    morceaux: list[Morceau], question: str, budget: int, tout_si_possible: bool
) -> list[Morceau]:
    """Morceaux à envoyer : tous s'ils tiennent dans le budget (`tout_si_possible`), sinon ceux qui
    partagent le plus de mots avec la question (à égalité, les plus récents)."""
    if tout_si_possible and sum(len(m.texte) for m in morceaux) <= budget:
        return morceaux
    cles = mots(question)
    notes = [
        (len(cles & mots(m.source + " " + m.texte)), m.date, i) for i, m in enumerate(morceaux)
    ]
    gardes, total = [], 0
    for score, _, i in sorted(notes, reverse=True):
        if not tout_si_possible and score == 0:
            break
        if total + len(morceaux[i].texte) > budget:
            continue
        gardes.append(i)
        total += len(morceaux[i].texte)
    return [morceaux[i] for i in sorted(gardes)]


def message(
    conn: sqlite3.Connection,
    question: str,
    jour: dt.date,
    historique: list[dict],
    heure: str | None = None,
) -> str:
    etat = etat_du_moment(conn, jour) + (f"\nHeure actuelle : {heure}." if heure else "")
    parties = ["<etat>", etat, "</etat>", "<jarvis>", systeme.pour_claude(conn), "</jarvis>"]
    if methode_txt := methode.pour_claude():  # ses objectifs : la Boussole, ses atouts, son PAO
        parties.append(methode_txt)
    parties.append("<memoire_jarvis>")
    for m in choisir(memoire(conn), question, BUDGET_JARVIS, tout_si_possible=True):
        parties.append(f"[{m.source}]\n{m.texte}")
    parties.append("</memoire_jarvis>")
    notes = choisir(coffre(resume.dossier_obsidian().parent), question, BUDGET_COFFRE, False)
    if notes:
        parties.append("<notes_obsidian>")
        parties += [f"[{m.source}]\n{m.texte}" for m in notes]
        parties.append("</notes_obsidian>")
    if extraits := savoirs.pour_claude(conn, mots(question)):
        parties.append("<fichiers_de_cours>")
        parties += [f"[{source}]\n{texte}" for source, texte in extraits]
        parties.append("</fichiers_de_cours>")
    if historique:
        parties.append("<conversation_precedente>")
        parties += [f"{h['de']} : {h['texte']}" for h in historique[-6:]]
        parties.append("</conversation_precedente>")
    parties.append(f"<question>\n{question}\n</question>")
    return "\n".join(parties)


def repondre(
    conn: sqlite3.Connection,
    question: str,
    jour: dt.date,
    historique: list[dict] | None = None,
    heure: str | None = None,
) -> dict:
    """Réponse de Claude : {"reponse", "sources", "actions", "a_noter"} (actions demandées, à
    faire par `discussion.executer` ; ce que Tim a raconté, pour la note du jour). IAIndisponible si Claude ne répond pas."""
    sortie = ia.appeler(
        message(conn, question, jour, historique or [], heure),
        CONSIGNE,
        SCHEMA,
        modele=MODELE,
        delai=DELAI_S,
    )
    texte = str(sortie.get("reponse") or "").strip()
    if not texte:
        raise ia.IAIndisponible("Claude a renvoyé une réponse vide.")
    sources = [str(s)[:120] for s in sortie.get("sources") or [] if str(s).strip()][:8]
    actions = [
        a
        for a in sortie.get("actions") or []
        if isinstance(a, dict) and a.get("type") in discussion.TYPES
    ][:5]
    a_noter = str(sortie.get("a_noter") or "").strip()[:2000]
    return {"reponse": texte, "sources": sources, "actions": actions, "a_noter": a_noter}
