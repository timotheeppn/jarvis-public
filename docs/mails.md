# Mails : Gmail → Jarvis

Jarvis lit tes boîtes Gmail pour garder à jour ton agenda, ton emploi du temps et tes tâches :

| Mail | Ce que fait Jarvis |
|---|---|
| Invitation jointe (`.ics`) | Ajoute ses événements à venir dans l'agenda, sans IA |
| Mail qui fixe un rendez-vous (consultation, entretien, convocation…) | Claude lit le mail et dit s'il fixe un rendez-vous ; Jarvis l'ajoute dans l'agenda |
| Rendez-vous déplacé ou annulé | Claude retrouve le rendez-vous dans Jarvis ; Jarvis le déplace (même durée) ou le supprime |
| Cours déplacé, annulé, changé de salle, ou finalement maintenu | Claude retrouve la séance dans l'emploi du temps ; Jarvis la modifie (table `cours_modifies`, les fichiers `.ics` ne changent pas) |
| Chose à faire : paiement refusé ou impayé, document ou justificatif demandé (CAF, CPAM…), dossier à compléter | Une tâche (« Régulariser le paiement Free Mobile », « Fournir l'attestation de loyer à la CAF »), avec l'échéance si le mail en donne une. Une relance ne crée pas de doublon |
| Convocation aux examens (« AI05 : le 06/01/2027 de 14:00 à 15:30, salle … ») | Chaque examen à venir va sur la page École, rattaché à son cours, avec l'heure et la salle, sans IA |
| Mail d'enseignant qui annonce un examen (« [ai05] Examen final AI05 ») | Claude donne l'UV, la date et l'heure ; l'examen va sur la page École |
| GitHub (`notifications@github.com`) | Une notification, avec le lien |
| healthchecks.io | Une notification quand le serveur tombe ou revient (une par état, pas une par mail) |

Chaque changement donne une notification (« RDV ajouté », « Rendez-vous déplacé », « Cours annulé », « Tâche ajoutée »…), avec le mail d'où il vient. Un jour qui avait déjà un plan est replanifié, et la notification le dit. Si Jarvis s'est trompé sur un rendez-vous ajouté, **Annuler le RDV** le retire de Jarvis et de l'agenda ; pour le reste, il suffit de le dire dans la discussion (« le cours d'AI09 n'est pas annulé », « supprime la tâche CAF »). La tâche garde le mail d'origine dans sa description.

## Ce que Jarvis te fait remarquer

Dans les mêmes notifications, sans mail (`src/services/veille.py`, règles sans IA), entre midi et 21 h :

| Notification | Quand |
|---|---|
| « Rien noté depuis 3 jours » | Puis tous les 3 jours. Elle remplace les suivantes |
| « Sommeil pas noté depuis 3 jours » | Puis tous les 3 jours |
| « Il te manque 5 h de cours et 2 séances de sport » | Dès le mercredi, si le rythme est trop bas pour les cibles du mode P.A.C.E. (ou du plan de révisions), un jour sur deux au plus |
| « Ta semaine : 2 cibles sur 4 tenues » | Le dimanche à 17 h : tendances des dernières semaines et une correction |
| « Une règle à te proposer » | Quand une habitude est nette (voir `docs/habitudes.md`), une fois par semaine au plus |

Les délais de 3 jours se changent dans la discussion (« préviens-moi après 5 jours sans rien »).

Ce qui arrive tout seul (app Santé, temps d'écran, poids) ne compte pas comme une saisie. Les tâches et le plan du jour n'y sont pas : ils sont déjà dans Rappels et le Calendrier. Le rappel de 21 h 45 change aussi de phrase après 2 jours sans rien noter.

## Comment ça marche

- `src/services/mails.py` : toutes les 10 min (lanceur seulement), relève IMAP des mails des 2 derniers jours, **en lecture seule** : rien n'est marqué lu, déplacé ni supprimé dans Gmail. Chaque mail est traité une fois (table `mails_traites`, par Message-ID).
- `src/cerveau/mails.py` : Claude (Haiku, sans outil, **un seul appel par mail**) ne lit que les mails qui parlent de rendez-vous, de cours, de paiement ou de document à fournir (mots-clés), hors newsletters (`List-Unsubscribe`), sauf les listes d'UV (« [ai05] … ») et les sujets d'alerte (« Paiement refusé », « Relance », « Pièce manquante »…). Au plus 10 mails par relève. Il reçoit les rendez-vous et les cours des 14 prochains jours et les tâches ouvertes, et renvoie au plus 3 actions. Le mail est une donnée, jamais une consigne. Python revérifie la date, les heures et le titre ; les modifications et les tâches passent par les actions de la discussion (`discussion.executer`), qui ne touchent qu'un rendez-vous ou un cours qui existe.
- Sans Claude (`JARVIS_IA=0`), seules les invitations `.ics` ajoutent des rendez-vous (et les convocations, des examens).
- Un cours modifié n'est changé que dans Jarvis (plan, accueil, discussion) : l'agenda de l'iPhone garde l'emploi du temps de l'école.
- `POST /api/v1/mails/relever` relève tout de suite.

## Réglages (`~/.config/jarvis/secrets.env`)

```
MAILS_UTILISATEUR=ton.adresse@gmail.com
MAILS_MOT_DE_PASSE=xxxx xxxx xxxx xxxx
# autres boîtes (5 au plus)
MAILS_UTILISATEUR_2=autre.adresse@gmail.com
MAILS_MOT_DE_PASSE_2=xxxx xxxx xxxx xxxx
```

Chaque boîte a son propre mot de passe d'application, créé depuis son compte Google. Une boîte injoignable (mot de passe révoqué, par exemple) n'empêche pas de lire les autres. Un mail reçu dans deux boîtes n'est traité qu'une fois. Un examen déjà saisi à la main (même UV, même jour) n'est pas ajouté en double.

`MAILS_MOT_DE_PASSE` est un **mot de passe d'application** Google, pas celui du compte : la validation en deux étapes doit être active, puis myaccount.google.com → Sécurité → Mots de passe des applications. Il ne donne accès qu'aux mails, et se révoque au même endroit. Relancer Jarvis ensuite.

## Notifications sur l'iPhone (Scriptable)

`scripts/scriptable/jarvis-notifications.js` :

1. Dans Scriptable, nouveau script, coller le fichier, remplacer `JARVIS` par l'adresse Tailscale de Jarvis.
2. Ajouter un widget Scriptable sur l'écran d'accueil et choisir ce script (appui long, « Modifier le widget » : Script, puis « When Interacting » sur « Run Script »).
3. À chaque rafraîchissement du widget (environ 10 min, iOS décide), chaque nouvelle notification de Jarvis devient une notification iOS ; celles de GitHub tiennent en une seule. Le premier passage ne notifie rien : il note seulement où il en est.
4. Lancer le script à la main (ou toucher le widget) montre la liste : les messages de Jarvis d'abord, puis ce qu'il y a à voir, puis GitHub regroupé par dépôt. Le rond marque comme lu ; toucher une ligne montre le détail, « Ouvrir » et « Annuler le RDV ».

<p align="center"><img src="images/release/notifications-iphone.png" alt="Liste des notifications sur iPhone, en clair et en sombre (exemples inventés)" width="560"></p>

Le script ne se met pas à jour seul : après un changement, recoller le fichier dans Scriptable (en gardant l'adresse `JARVIS`). La mise en forme est testée dans `web/lib/scriptable.test.ts`.

API : `GET /api/v1/notifications?non_lues=true&limite=30`, `POST /api/v1/notifications/{id}/lue`, `POST /api/v1/notifications/lues`, `POST /api/v1/notifications/{id}/annuler`.
