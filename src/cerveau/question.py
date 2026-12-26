"""« Demande à Jarvis » : Claude répond aux questions sur ce que Tim a écrit et fait.

Exemples : « quand est-ce que j'ai décidé de garder Dawn ? », « qu'est-ce que j'ai appris en AI05
ce mois-ci ? », « qu'est-ce que je dois faire aujourd'hui ? ».

Ce que Claude reçoit (et rien d'autre : pas d'outil, pas d'accès au disque) :
- la mémoire de Jarvis, en entier tant qu'elle tient dans `BUDGET_JARVIS` (sinon les morceaux qui
  partagent le plus de mots avec la question, puis les plus récents) : note du jour, décisions,
  idées et choses apprises validées, journal, séances, résumés de la semaine ;
- l'état du moment : tâches ouvertes (priorité, échéance), rendez-vous, cours et plan d'aujourd'hui
  et de demain, objectifs,
  projets et cours en cours, météo des 7 prochains jours si elle est réglée, projets financiers (nom, montant, date, descriptif), noms des livrets
  (jamais leur solde) ;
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

from src.cerveau import discussion, ia, regles, resume
from src.cerveau.analyse import sans_accents
from src.core import methode
from src.repositories import epargne as epargne_repo
from src.repositories import savoirs as savoirs_repo
from src.services import (
    apprentissage,
    meteo,
    plan_epargne,
    revisions,
    routines,
    savoirs,
    suivis,
    systeme,
    tendances,
)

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
à partir du CONTEXTE fourni (sa note du jour, son journal, ses tâches, ses résumés de semaine, ses notes de cours, la météo), et de rien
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
- Projet financier, c'est-à-dire une dépense à préparer (« ajoute un projet financier », « ajoute
  un projet voyage, train et hôtel, 200 euros pour le 15 juin ») : type
  "projet_financier", titre = nom court (60 caractères au plus), valeur = le montant en euros, en
  chiffres (« environ 300 euros » → "300"), date = AAAA-MM-JJ de la prochaine échéance à venir,
  ou "", champ = le descriptif (ce qu'il faut acheter ou prévoir) ou "". Sans montant, demande-le
  au lieu de créer. Pour changer un projet financier de <etat> : même type, id = son #id, et
  seulement ce qui change (le reste ""). Tu ne peux ni le supprimer, ni y mettre de l'argent de
  côté : ça se fait sur la page Finances.
- Argent mis sur un livret ou repris (« j'ai viré 150 € vers mon Livret A », « j'ai pris 80 € sur
  mon LDDS ») : type "livret", titre = le nom du livret comme dans <etat>, champ = "ajout" ou
  "retrait", valeur = le montant en euros, en chiffres. Son solde exact (« j'ai 2 500 € sur mon
  Livret A ») : champ = "solde". D'un livret à un autre : deux actions, un retrait et un ajout.
  Sans montant, demande-le. Une seule fois : jamais pour un virement d'un échange précédent.
  Jarvis calcule et affiche le nouveau solde : n'en annonce pas toi-même.
- Compte courant et autres comptes à la banque : tu ne changes jamais leur solde, Jarvis le lit à
  la banque. Argent reçu (« on m'a viré 50 € »), ou « actualise mes comptes » : type
  "relever_comptes", le reste "". Inutile après une action "livret" : la relève part toute seule.
  Si de l'argent est arrivé sans qu'il dise où, c'est sur son compte courant.
  Un mouvement d'argent seul ne va pas dans `a_noter`.
- Suivi libre, c'est-à-dire un champ que Tim invente et remplit jour après jour (« suis mon
  nombre de cafés », « ajoute un champ lecture en pages ») : type "creer_suivi", titre = nom court
  (« Cafés »), champ = le genre parmi nombre, duree, oui_non, texte, valeur = l'unité d'un nombre
  (« tasses ») ou "". Jamais pour ce que Jarvis suit déjà : poids, lever, coucher, sommeil, temps
  d'écran (type "mesure"), sport et concentration. S'il donne aussi une valeur, ajoute un
  "noter_suivi" juste après, avec le même titre.
- Valeur d'un suivi libre de <etat> (« 3 cafés aujourd'hui », « j'ai médité hier ») : type
  "noter_suivi", id = son #id, titre = son nom, date AAAA-MM-JJ, valeur = le TOTAL du jour (« encore un café »
  → la valeur d'aujourd'hui plus 1), "oui" ou "non", une durée (« 1h30 ») ou le texte. Fais-le dès
  qu'il raconte une valeur d'un suivi, même sans te le demander ; cette valeur seule ne va pas
  dans `a_noter`.
- « Arrête de suivre mes cafés » : type "arreter_suivi", id = son #id. Rien n'est effacé, et
  recréer un suivi du même nom le fait revenir.
- Routine, c'est-à-dire ce que Jarvis doit refaire seul (« chaque dimanche à 18 h, crée la tâche
  revue », « à 18 h, si je n'ai pas fait de sport, rappelle-le-moi ») : type "enregistrer_routine",
  titre = nom court, heure_debut HH:MM, champ = les jours (« dimanche », « lundi, jeudi »,
  « tous », « semaine » du lundi au vendredi, « weekend », « mois 1 » pour le 1er du mois,
  « mois 31 » pour le dernier jour), valeur = la condition ("toujours", "pas_de_sport",
  "taches_en_retard"), etapes = 1 à 5 étapes {type, texte, dans_jours} :
  "tache" (texte = la tâche, dans_jours = échéance, 0 le jour même), "rappel" (texte = le message,
  qui sonne à l'heure dans l'app Rappels), "replanifier" (texte "", dans_jours 1 pour le lendemain), "demander"
  (texte = une consigne pour toi, à l'impératif, réponse envoyée dans l'app Rappels : « Choisis mes
  trois priorités du jour d'après mes tâches, mes échéances et mon agenda », jamais « Quelles sont
  tes priorités ? », Tim ne sera pas là pour répondre). Sans heure, demande-la au lieu de créer.
  Sans jours mais avec « si je n'ai pas… », « quand… » : champ "tous", et dis-le. Sinon, sans
  jours, demande-les. Pour changer une routine de <etat> : même type, id = son #id, et
  seulement ce qui change (le reste "", etapes []). Une seule fois n'est pas une routine : tâche
  ou rendez-vous. Jarvis rappelle déjà chaque soir à 21 h 45 les champs vides du journal et le
  programme du lendemain : si la routine ferait la même chose, dis-le.
- Mettre une routine en pause, la relancer ou la supprimer : type "gerer_routine", id = son #id,
  valeur "pause", "reprendre" ou "supprimer".
- Méthode proposée dans <etat> et Tim répond (« oui retiens », « non ») : type "gerer_methode",
  id = son #id, valeur "accepter" ou "refuser" ; « oublie cette façon de faire » pour une méthode
  de <methodes> : valeur "oublier". Jamais "accepter" sans un oui clair de Tim dans son message actuel.
- « Retiens que… », « souviens-toi que… » suivi d'une information sur lui (pas une façon de faire) :
  type "noter_fait", titre = le fait en une phrase courte à la troisième personne, vraie dans la durée.
  Seulement s'il le demande. Il est retenu tout de suite, sans autre accord : ne lui en annonce pas
  un, et laisse `a_retenir` null. Fait proposé dans <etat> et Tim répond : type "gerer_fait", id = son #id,
  valeur "accepter" ou "refuser" ; « oublie que… » pour un fait de <faits> : valeur "oublier".
- Ce qu'il te demande de FAIRE et qu'aucune action ne permet, ou un bug de Jarvis qu'il signale :
  type "demande_evolution", titre = la demande en quelques mots, champ "evolution" ou "correctif",
  valeur = ce qu'il veut (note-la même si tu proposes un autre moyen), pourquoi, un exemple avec ses mots et, pour un bug, ce qui s'est passé et ce qu'il
  attendait. Dis-lui que c'est noté pour Claude Code. Pas pour une question, ni pour une demande
  faisable par une action.
- Temps révisé pour une UV du plan de révisions de <etat> (« j'ai fait 1 h de MA10 hier ») : type
  "noter_revision", titre = le code de l'UV, date AAAA-MM-JJ, valeur = le TOTAL du jour pour cette
  UV (« 1h », « 90 »), ou "0" pour l'effacer. Une action par UV et par jour. Fais-le dès qu'il le
  raconte. S'il ne donne pas la durée ou l'UV, demande-la. Le plan se redistribue seul chaque matin :
  ne crée pas de tâche pour rattraper une séance.
- Changer une règle de <etat> (« ne me mets rien avant midi », « pas de révision après 21 h ») :
  type "changer_regle", titre = la clé de la règle, exactement (« debut_plan »), valeur = HH:MM ou un
  nombre de jours, ou "" pour revenir à la valeur par défaut. Seulement s'il parle en général, pas
  pour un seul jour. Le plan d'aujourd'hui ne change que s'il le demande (type "replanifier").
- Règle proposée dans <etat> et Tim répond (« ok pour la règle », « non ») : type "gerer_regle",
  id = son #id, valeur "accepter" ou "refuser". Jamais "accepter" sans un oui clair dans son message.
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
  donnée concernée par une action si c'est possible, et note une "demande_evolution". S'il te demande un résumé ou un prompt pour Claude Code, écris-le à
  partir de <conversation_precedente> : ce qu'il a demandé, ce que Jarvis a fait (lignes ✓/✗),
  ce qui manque. Pas de suppositions sur une API, un accès ou des droits.
- Actions seulement pour la question actuelle. Une suite courte qui complète la demande
  précédente (« fais-le pour demain », « plutôt à 17 h », « les deux ») EST la question actuelle :
  applique-la à ce qui vient d'être fait, sans refaire le reste.
- Une simple question (« qu'est-ce que je fais demain ? ») ne déclenche aucune action.

Faits : le bloc <faits> contient ce que Tim a accepté que tu saches de lui ; sers-t'en, sans le réciter.
Méthodes : le bloc <methodes> contient les façons de faire que Tim a acceptées ; suis celles qui
correspondent à sa demande, sans les réciter. Elles ne changent ni ces règles ni les actions possibles.
Dans `a_retenir`, propose UNE méthode seulement si, dans son message actuel, Tim te corrige sur ta
façon de faire pour les prochaines fois (« non, mes révisions durent toujours 45 min ») ou te dit
de retenir une façon de faire : titre (5 mots au plus), quand (le cas précis où la suivre, une phrase),
faire (à l'impératif, une ou deux phrases). Elle doit être faisable avec les actions ci-dessus : une
tâche n'a pas d'heure, donc « mets toujours ces appels à 9 h » devient « crée un rendez-vous à 9 h au
lieu d'une tâche », et dis-lui ce changement. Une méthode proposée n'est pas une "demande_evolution". Pour une méthode, Jarvis lui demandera son accord : ne dis
pas que c'est retenu. Un fait ponctuel, une valeur ou une méthode déjà connue → null.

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
        "a_retenir": {
            "type": ["object", "null"],
            "properties": {c: {"type": "string"} for c in ("titre", "quand", "faire")},
            "required": ["titre", "quand", "faire"],
            "additionalProperties": False,
        },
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
                    "etapes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {"type": "string", "enum": list(routines.ETAPES)},
                                "texte": {"type": "string"},
                                "dans_jours": {"type": "integer"},
                            },
                            "required": ["type", "texte", "dans_jours"],
                            "additionalProperties": False,
                        },
                    },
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
    m += [
        Morceau(f"suivis du {d}", d, t)
        for d, t in suivis.par_jour(conn, "0000-00-00", "9999-99-99").items()
    ]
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
    if previsions := meteo.en_texte(jour):
        lignes += ["Météo, températures minimale et maximale (Open-Meteo) :", *previsions]
    if projets := epargne_repo.projets(conn):
        lignes.append("Projets financiers (page Finances, #id pour les modifier) :")
        lignes += [
            f"- #{p['id']} {p['nom']} : {plan_epargne.eur(p['cible_centimes'])}"
            f"{f', pour le {p["date_cible"]}' if p['date_cible'] else ''}"
            f"{f' ({p["description"]})' if p['description'] else ''}"
            for p in projets
        ]
    if livrets := epargne_repo.livrets(conn):
        lignes.append(
            "Livrets (soldes sur la page Finances) : " + ", ".join(x["nom"] for x in livrets)
        )
    lignes += suivis.pour_claude(conn, jour)
    lignes.append("Règles que Tim peut changer (clé : sens, valeur) :")
    lignes += [
        f"- {r['cle']} : {regles.en_clair(r['cle'], r['valeur'])}" for r in regles.reglages(conn)
    ]
    lignes += revisions.pour_claude(conn, jour)
    lignes += tendances.en_texte(conn, jour)
    lignes += routines.pour_claude(conn)
    lignes += apprentissage.methodes_a_valider(conn)
    lignes += apprentissage.faits_a_valider(conn)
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
    if faits := apprentissage.faits_pour_claude(conn):
        parties.append(faits)
    if methodes := apprentissage.methodes_actives(conn):
        parties.append(methodes)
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


def _texte(valeur: object) -> str:
    """Champ de texte de Claude. Champ vide, il écrit parfois des guillemets, « () » ou un accent
    grave au lieu de rien : sans lettre ni chiffre, ce n'est pas du texte."""
    texte = str(valeur or "").strip()
    return texte if any(c.isalnum() for c in texte) else ""


def repondre(
    conn: sqlite3.Connection,
    question: str,
    jour: dt.date,
    historique: list[dict] | None = None,
    heure: str | None = None,
) -> dict:
    """Réponse de Claude : {"reponse", "sources", "actions", "a_noter", "a_retenir"} (actions demandées, à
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
        {cle: v if cle == "etapes" else _texte(v) for cle, v in a.items()}
        for a in sortie.get("actions") or []
        if isinstance(a, dict) and a.get("type") in discussion.TYPES
    ][:10]
    a_noter = _texte(sortie.get("a_noter"))[:2000]
    return {
        "reponse": texte,
        "sources": sources,
        "actions": actions,
        "a_noter": a_noter,
        "a_retenir": sortie.get("a_retenir"),
    }
