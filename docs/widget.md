# Widget iPhone : tâches du jour

> Autre script Scriptable : le minuteur Pomodoro, qui marche sans réseau ([minuteur.md](minuteur.md)).

Un widget d'écran d'accueil fait avec [Scriptable](https://scriptable.app) (app iOS gratuite qui
exécute du JavaScript). Script : [`scripts/scriptable/jarvis-taches.js`](../scripts/scriptable/jarvis-taches.js).

## Ce qu'il fait

- Montre les tâches **à faire aujourd'hui et en retard** (cercle rouge pour le retard), celles de
  la note du jour et de la page Objectifs qui ne sont rangées dans aucun objectif.
- **Toucher une tâche** (widget moyen ou grand) la coche : Scriptable s'ouvre un instant et montre
  la liste à jour.
- **Toucher ailleurs** ouvre la page Objectifs de Jarvis : liste, calendrier, ajout de tâches.
- Se rafraîchit tout seul (iOS décide du moment, en général toutes les 15 minutes environ).

## Installer

1. Installer **Scriptable** depuis l'App Store.
2. Dans Scriptable : **+**, coller le contenu de `jarvis-taches.js`, nommer le script
   **Jarvis Tâches** (le nom sert aux liens du widget).
3. Remplacer l'adresse de la ligne `const JARVIS = …` par celle de Jarvis dans Tailscale (celle
   qu'on ouvre dans Safari), sans « / » final.
4. Lancer le script une fois dans Scriptable : la liste doit s'afficher.
5. Écran d'accueil : appui long → **+** → Scriptable → taille **moyenne** ou **grande** →
   Ajouter, puis appui long sur le widget → Modifier le widget → Script : **Jarvis Tâches**.

L'iPhone doit être connecté à Tailscale, et Jarvis allumé sur le PC.

## Sécurité

Aucun jeton dans le script : il passe par le relais web de Jarvis (`/api/jarvis/…`), joignable
seulement dans le réseau Tailscale, comme l'interface elle-même. Pour cocher, il envoie l'en-tête
`Origin` de Jarvis, que le relais exige pour toute écriture.

## Limites (iOS)

- Cocher **dans** le widget sans ouvrir d'app demande une vraie app iOS (Swift, App Intents),
  donc un Mac avec Xcode. Avec Scriptable, l'app s'ouvre un instant.
- Le petit widget n'a qu'une zone à toucher : il ouvre Jarvis, il ne coche pas.
- Un lien ouvre Safari, pas Jarvis installé sur l'écran d'accueil (iOS ne permet pas de cibler
  une app web installée).
