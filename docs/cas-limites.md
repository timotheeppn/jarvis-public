# Cas limites testés

Recherche du 26 décembre 2026 : dates rares, changement d'heure, valeurs extrêmes, deux appareils à la fois, petits écrans, services en panne. Chaque bug corrigé a son test (`tests/test_cas_limites.py`, `web/e2e/limites.spec.ts`, `web/e2e/journal.spec.ts`).

## Dates et heures

| Cas | Avant | Maintenant |
|---|---|---|
| « 29 février » dans une note, une année sans 29 février | date ignorée | prochaine année bissextile (2028) |
| Fins de mois, 1er janvier, 31 avril | bon | bon |
| Semaine 53 (28 décembre 2026) : revue longue un dimanche sur deux | deux revues longues ou courtes de suite | l'alternance continue |
| Cours une semaine sur deux, ou répété N fois | mauvaises semaines, nombre faux | dates exactes |
| Répétition avec un intervalle de 0 | page en panne | lue comme chaque semaine |
| Séance déplacée ou annulée dans le Calendrier | en double, ou toujours comptée | à sa nouvelle place, ou absente |
| Chrono et nuit pendant le changement d'heure | une heure en trop ou en moins | durée réelle |
| Date impossible dans l'adresse (`2027-02-29`) | date fausse affichée | la page s'ouvre sur aujourd'hui |
| Chrono et minuteur qui passent minuit | bon | bon |

## Deux appareils, doubles appuis

| Cas | Avant | Maintenant |
|---|---|---|
| Double appui sur « Commencer » | deux séances ouvertes possibles | une seule |
| Ajouts de temps au même instant | une partie perdue | tous comptés |
| Journal resté ouvert sur le PC, rempli entre-temps sur le téléphone | la saisie du téléphone effacée | seuls les champs modifiés sont envoyés |

## Valeurs extrêmes

| Cas | Avant | Maintenant |
|---|---|---|
| Date hors calendrier, identifiant géant, nombre infini | erreur 500 | refus expliqué |
| Minuteur sur un objectif supprimé | erreur 500 | refus expliqué |
| 200 tâches, 10 h de sport, montants à neuf chiffres | bon | bon |

## Écrans

| Cas | Avant | Maintenant |
|---|---|---|
| Mot plus long que l'écran dans un titre | sort de l'écran | passe à la ligne |
| Téléphone de 320 px | filtres des Logs, « Noter » coupés ; champ des frais écrasé | tout est visible |
| iPhone couché | les deux boutons de menu se chevauchaient | séparés |

## Services en panne

| Cas | Comportement (déjà en place) |
|---|---|
| Agenda injoignable | le reste s'affiche, un message le dit |
| Claude indisponible | réponses et plan par règles, sans IA |
| PC éteint | page « Jarvis est éteint » avec son minuteur |
| Mise à jour qui échoue | retour à la version et à la base d'avant |

## Limites connues, non corrigées

- Minuteur Pomodoro lancé entre 2 h et 3 h la nuit du changement d'heure : la fin peut être décalée d'une heure.
- « 24/7 », « 5/10 » ou « 1/2 heure » dans une note peuvent être lus comme des dates (24 juillet, 5 octobre, 1er février) ; la proposition se corrige avant validation.
- Chrono oublié toute la nuit : plafonné à 10 h, mais compté.
- Texte du navigateur agrandi à 200 % sur un écran de téléphone : quelques lignes dépassent encore (Santé, Système).
