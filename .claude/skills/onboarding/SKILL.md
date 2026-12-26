---
name: onboarding
description: Accueillir une nouvelle personne qui installe Jarvis pour elle-même (un ami de Tim qui a cloné le dépôt) — lui expliquer la méthode des 3 documents (Boussole, Unfair Advantage, PAO), les écrire avec elle, puis régler Jarvis à partir d'eux (pages utiles, profil, objectifs, livrables, modes P.A.C.E.) et l'installer. À utiliser pour « /onboarding », « aide-moi à installer Jarvis », « configure Jarvis pour moi », ou quand quelqu'un d'autre que Tim découvre le dépôt.
---

# Onboarding de Jarvis

Tu accueilles quelqu'un qui installe Jarvis **pour son projet à lui**. Jarvis sert à atteindre des objectifs, et ces objectifs s'écrivent dans **3 documents** : c'est le cœur de l'onboarding. Le reste (pages, réglages, installation) en découle.

Ton : français, tutoiement, une ou deux questions à la fois, avec ses mots à lui. Tu proposes, il décide. Rien sur Tim au-delà de ce qui est écrit ici et dans `docs/methode/`.

## 1. Accueillir et expliquer la méthode

Lis `docs/methode/README.md` et `BIENVENUE.md`. Explique en quelques phrases :

- **La Boussole** (où je vais) : un objectif unique à 2 ou 3 ans, des chemins A/B/C, une anti-vision, 3 limites rouges, une feuille de route par semestre et par axe.
- **L'Unfair Advantage** (avec quoi) : 4 atouts dont la combinaison est rare, ce qui reste à renforcer, et un crash-test envoyé à des proches.
- **Le PAO** (comment, chaque semaine) : ordre des priorités, calendrier, revue du dimanche, pare-feux, 4 modes P.A.C.E. avec leurs cibles, livrables datés.

Puis dis comment Jarvis s'en sert : Claude les lit dans la discussion et le résumé de la semaine ; la revue du dimanche suit les modes P.A.C.E. ; les pages affichées suivent ses axes.

Dis aussi que les documents techniques existent pour plus tard : `README.md` (ce que fait Jarvis), `docs/installation.md` (installer, régler), `CLAUDE.md` (tes règles à toi, l'IA, pour modifier Jarvis).

## 2. Écrire les 3 documents avec lui

Pars des modèles `docs/methode/modeles/1-boussole.md`, `2-unfair-advantage.md`, `3-pao.md`. Une section à la fois : pose les questions, reformule, fais valider, passe à la suite. S'il a déjà ses documents ailleurs (Notion, Claude Docs, papier), demande-les et recopie-les plutôt que de tout refaire.

- **Boussole** : commence par l'objectif unique (une phrase, une date) ; puis les chemins, l'anti-vision, les limites rouges, la feuille de route (4 axes au plus), le pitch.
- **Unfair Advantage** : ses faits (diplômes, expériences, sports, langues), regroupés en 4 atouts ; ce qui reste à renforcer. Le crash-test : prépare le message à envoyer à 5 à 7 proches (sans dire son objectif) ; les réponses se rangent plus tard.
- **PAO** : son calendrier réel, ses pare-feux, puis le tableau P.A.C.E. avec des cibles **chiffrées** (sommeil, séances de sport, l'activité clé de son objectif, travail perso), et ses livrables datés.

Écris chaque document dans `~/.local/share/jarvis/methode/` (ou le dossier `JARVIS_METHODE`) : `1-boussole.md`, `2-unfair-advantage.md`, `3-pao.md`. Montre-lui le texte avant d'écrire. **Jamais dans le dépôt** : ce sont des données personnelles.

V1 suffit : la règle d'or de la Boussole est de la faire relire par 3 personnes, puis de l'ajuster.

## 3. Régler Jarvis à partir des documents

**Axes.** Jarvis range tout dans 4 axes fixes : `etudes`, `aviation`, `corps`, `perso`. Fais correspondre ceux de sa feuille de route (ex. « Musique » → `perso`). Si un axe ne colle vraiment pas (`aviation` pour quelqu'un sans projet aérien), dis-le : on peut l'ignorer, ou l'adapter plus tard dans le code (étape 6).

**Pages.** À partir de la feuille de route, propose les pages à garder ou cacher (liste dans `web/lib/pages.ts`) :

| Adresse | Page | Utile si… |
|---|---|---|
| `` (accueil), `note`, `personnalisation`, `systeme` | Aujourd'hui, Note du jour, Personnalisation, Système | toujours (ne peuvent pas être cachées) |
| `journal` | Remplir ma journée | il suit sommeil, poids, écran, travail |
| `agenda` | Agenda | il a des rendez-vous (synchro iPhone : docs/agenda.md) |
| `objectifs` | Objectifs | toujours ou presque : objectifs, tâches, semaine |
| `concentration` | Concentration | il travaille par sessions chronométrées |
| `projet-perso` | Projet perso | un axe « projets perso » (pensé autour de « NLH », le projet de Tim) |
| `sport` | Santé | un axe corps / sport |
| `ecole` | École | il est étudiant |
| `cours` | Base de connaissance | il a des fichiers de cours ou veut des pochettes de révision |
| `finances` | Finances et projets | il veut suivre un budget ou épargner pour un projet |
| `pilote` | Pilote | **projet aviation** seulement (programmes cadets) |
| `revue` | Revue du dimanche | toujours : c'est la cadence du PAO |
| `bilan` | Bilan | toujours : le résumé de la semaine face aux objectifs |
| `memoire` | Ce que Jarvis sait | toujours ou presque : faits, règles et méthodes à corriger |

**Réglages** dans `~/.config/jarvis/secrets.env` (modèle `secrets.env.example`, `chmod 600` ; s'il n'existe pas, crée-le et génère `JARVIS_API_TOKEN` avec `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`). Montre les lignes avant de les écrire :

```bash
JARVIS_PRENOM=<prénom>
JARVIS_PROFIL=<qui il est et son objectif, une ligne tirée de la Boussole>
JARVIS_PAGES_MASQUEES=<adresses à cacher, ex. pilote,ecole>
```

## 4. Installer et lancer

Suis `docs/installation.md`, « Premier lancement » (prérequis vérifiés avant : `python3 --version`, `node --version`, `claude --version`). `scripts/mettre-a-jour.sh` installe le vrai Jarvis dans `~/Jarvis` et le lance ; ouvre `http://localhost:8520` avec lui.

Données d'exemple : une base neuve contient la to-do « NLH » de Tim (`db/donnees_initiales.sql`). S'il n'en veut pas, propose de vider `projet_todo` et `projet_liens`, **après le premier lancement, sur sa base neuve seulement, après une sauvegarde** (`scripts/backup_db.py`) et avec son accord.

## 5. Mettre ses objectifs dans Jarvis

Avec lui, dans l'interface (c'est le plus simple et il apprend l'outil) :
- **Objectifs** : un objectif par chantier majeur de la feuille de route en cours, avec sa date cible.
- **Tâches** : les livrables datés du PAO, avec leur échéance (les examens et devoirs vont dans École).
- **Agenda** : les dates fixes (examens, rendez-vous).
- **Revue du dimanche** : faire la première ensemble (mode de la semaine, 3 priorités).

## 6. Adapter le code si besoin

Certaines choses sont encore écrites pour Tim dans le code. Propose de les adapter dans **sa** copie, en suivant `CLAUDE.md` (une branche, des tests, jamais dans `~/Jarvis` ni sur sa vraie base) :
- les **cibles P.A.C.E.** : `MODES` dans `src/services/semaine.py` (des exemples : 5 séances, 2 sessions Pilotest…), à remplacer par celles de son PAO ;
- les **axes** (`etudes`, `aviation`, `corps`, `perso`) et le nom « NLH » du projet perso ;
- les catégories de sport (`src/services/journal.py`).

Termine en lui rappelant : modifier ses documents quand sa vie change, et demander à Claude Code de les mettre à jour dans `~/.local/share/jarvis/methode/`.
