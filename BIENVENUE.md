# Bienvenue dans Jarvis

Jarvis est le compagnon de Tim pour **atteindre ses objectifs** : note du jour triée par Claude, journal, objectifs, agenda, sport, études, projets… sur PC, iPhone et iPad. Tim te le passe pour que tu t'en serves pour **ton** projet. Tout reste sur ta machine.

Jarvis repose sur une méthode en **3 documents** qui décrivent ton projet perso. Sans eux, c'est un tableau de bord ; avec eux, il sait où tu vas et t'aide à y aller.

## Les 3 documents de base

| Document | La question | Ce qu'il contient |
|---|---|---|
| **1. La Boussole** | Où je vais ? | Ton objectif unique à 2 ou 3 ans, tes chemins (plan A, B, C), ton anti-vision, tes 3 limites rouges, ta feuille de route par semestre, ton pitch. |
| **2. L'Unfair Advantage** | Avec quoi ? | Tes 4 atouts combinés, ce qui reste à renforcer, et le crash-test : 5 questions à 5 à 7 proches pour vérifier ce que les autres voient en toi. |
| **3. Le PAO** | Comment, chaque semaine ? | Tes priorités, ton calendrier, la revue du dimanche, tes pare-feux, tes 4 modes P.A.C.E. (Nominal, Plan B, Dégradé, Survie) et leurs cibles, tes livrables datés. |

Jarvis les lit : la discussion (la nébuleuse) t'aide en gardant ton objectif en tête, le résumé de la semaine te juge face à ta Boussole et à ton PAO, la revue du dimanche suit tes modes P.A.C.E. Détails : [docs/methode/README.md](docs/methode/README.md), modèles vierges dans [docs/methode/modeles/](docs/methode/modeles/).

Ils sont **personnels** : ils restent sur ta machine (`~/.local/share/jarvis/methode/`), jamais dans le dépôt.

## En 3 étapes

1. **Récupère le code** : `git clone <adresse du dépôt> ~/Projets/jarvis`, puis `cd ~/Projets/jarvis`.
2. **Ouvre Claude Code dans ce dossier** (`claude`) et tape `/onboarding`.
3. **Laisse-toi guider.** Ton IA t'explique la méthode, écrit avec toi tes 3 documents (une partie à la fois, avec tes mots), puis règle Jarvis à partir d'eux : les pages utiles pour ton projet, ton profil, tes objectifs et tes livrables, et installe tout. Compte une heure ; le crash-test se fait ensuite, avec tes proches.

## Les pages, à partir de ta Boussole

Toutes les pages ne te serviront pas : **Pilote** suit le projet aviation de Tim, **École** est faite pour des études. Celles qui ne servent pas ta feuille de route sont cachées du menu, des onglets et de l'accueil (`JARVIS_PAGES_MASQUEES` dans `~/.config/jarvis/secrets.env`) ; elles restent joignables par leur adresse. L'onboarding le règle pour toi, avec ton prénom et ton profil (`JARVIS_PRENOM`, `JARVIS_PROFIL`).

## Ce qu'il te faut

- Linux, Python 3.12, Node.js 22.
- Conseillé : la CLI `claude` connectée à ton compte (sans elle, Jarvis marche, sans IA), et Tailscale pour l'ouvrir depuis ton téléphone.

## Pour l'installation et le code

- [README.md](README.md) : ce que fait Jarvis, page par page.
- [docs/installation.md](docs/installation.md) : installation, réglages, iPhone, sauvegardes.
- [CLAUDE.md](CLAUDE.md) : les règles que ton IA suit pour modifier Jarvis sans casser tes données.
