# Minuteur iPhone : Pomodoro avec Scriptable

Un mini-app [Scriptable](https://scriptable.app) pour chronométrer ses séances de concentration
depuis l'iPhone, **même PC éteint ou sans réseau**. Script :
[`scripts/scriptable/jarvis-minuteur.js`](../scripts/scriptable/jarvis-minuteur.js).

## Ce qu'il fait

- **Une vraie interface plein écran** dès qu'on lance le script (ou qu'on touche le widget) :
  domaine en pastilles (École, Pilote, Projet perso, Sport, Autre), Pomodoro 25, 50 ou 90 min ou
  chrono libre, grand cadran avec la progression, boutons **Pause / Reprendre / Terminer**,
  annulation en deux touches. Thèmes clair et sombre, comme l'iPhone.
- **Plein écran** (icône en haut à droite) : fond noir, minutes et secondes en très grands
  chiffres, un bouton lecture/pause. **Bruit blanc** (bruit brun doux) en bas à droite.
- **Alerte de fin, même téléphone verrouillé** : une vraie notification iOS sonne à la fin du
  Pomodoro (une pause la décale d'autant). Ensuite : pause de 5 min (avec sa propre alerte) ou
  séance suivante.
- **Widget** (écran d'accueil ou écran verrouillé) : pendant une séance, le domaine, le compte à
  rebours, l'heure de fin et une barre de progression ; en pause, le temps figé ; sinon, le temps
  de concentration du jour et la prochaine séance. Le toucher ouvre le minuteur.
- **Sans réseau** : l'interface s'affiche tout de suite, le réseau passe après (4 s au plus). La
  séance est gardée sur l'iPhone, puis envoyée à Jarvis dès qu'il répond. Elle compte alors dans
  la concentration du jour, le journal et le Bilan, **à sa vraie heure**, pauses retirées. Un
  renvoi n'est jamais compté deux fois. En haut de l'écran : « Jarvis connecté » ou « Hors ligne ».
- **Siri** : « Dis Siri, Jarvis Minuteur » lance un Pomodoro avec le dernier domaine et la dernière
  durée, ou arrête la séance en cours.

## Installer

1. Dans Scriptable : **+**, coller le contenu de `jarvis-minuteur.js`, nommer le script
   **Jarvis Minuteur** (le nom sert aux liens et à Siri).
2. Remplacer l'adresse de la ligne `const JARVIS = …` par celle de Jarvis dans Tailscale (la même
   que pour le widget des tâches, `docs/widget.md`), sans « / » final.
3. Lancer le script une fois et **autoriser les notifications** quand iOS le demande.
4. Widget : appui long sur l'écran d'accueil → **+** → Scriptable → petit ou moyen → Ajouter, puis
   appui long sur le widget → Modifier le widget → Script : **Jarvis Minuteur**. Sur l'écran
   verrouillé : Personnaliser → widgets → Scriptable (rectangulaire ou en ligne), même réglage.
5. Siri (facultatif) : app Raccourcis → nouveau raccourci → action Scriptable « Run Script » →
   Jarvis Minuteur, nommé « Jarvis Minuteur ».

## Limites

- Le compte à rebours du widget est dessiné par iOS : arrivé à zéro, iOS le fait repartir vers le
  haut jusqu'au prochain rafraîchissement du widget, qu'iOS décide (en général dans les minutes
  qui suivent). L'heure de fin affichée dessous reste juste, et l'alerte sonne à l'heure.
- Un widget ne peut pas avoir de boutons Pause ou Stop avec Scriptable : on touche le widget, le
  minuteur s'ouvre.
- Le bruit blanc et le son de fin dans l'interface s'arrêtent quand on la ferme ou qu'on verrouille
  le téléphone (la notification, elle, sonne toujours).
- Pas de « mode strict » : iOS ne laisse pas une app tierce bloquer les autres apps (pour ça :
  Réglages → Concentration).
- Les séances en attente vivent dans Scriptable : supprimer le script avant l'envoi les perd.

## Mise à jour du script

Remplacer tout le contenu du script dans Scriptable par la nouvelle version, puis remettre
l'adresse de Jarvis sur la ligne `const JARVIS = …`. Une séance en cours et les séances en attente
sont gardées (elles sont dans un fichier à part).

## Sécurité

Comme le widget des tâches : aucun jeton dans le script, il passe par le relais web de Jarvis
(`/api/jarvis/…`), joignable seulement dans le réseau Tailscale, et envoie l'en-tête `Origin` de
Jarvis que le relais exige pour une écriture.
