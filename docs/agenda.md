# Agenda local (Radicale)

Jarvis range ses tâches dans un agenda **chez toi** : [Radicale](https://radicale.org), un petit
serveur CalDAV en Python, sur le même PC. L'iPhone s'y abonne avec un compte CalDAV, sans service
en ligne.

| Sur le serveur | Sur l'iPhone | Sens |
|---|---|---|
| Liste **Jarvis** (rappels) | app **Rappels** | Les deux sens : tâches hors objectif (note du jour, page Objectifs) |
| Liste **École** (rappels) | app **Rappels** | Les deux sens : devoirs et examens de la page École (« Examen AI03 · … »), séances de révision du jour |
| Liste **Objectifs** (rappels) | app **Rappels** | Les deux sens : tâches des objectifs actifs ou en pause, nom de l'objectif dans les notes du rappel ; cocher sur l'iPhone fait avancer l'objectif |
| Agenda **Agenda** (événements) | app **Calendrier** | Tes rendez-vous, affichés dans Jarvis : page Aujourd'hui et vue Calendrier des tâches |

Dans la liste Jarvis, cocher, renommer, dater ou supprimer un rappel le fait dans Jarvis (en une
minute au plus), et inversement (aussitôt après le changement). Un rappel créé dans la liste
« Jarvis » de l'iPhone devient une tâche. Si les deux côtés changent la même tâche en même temps,
l'iPhone l'emporte. Notes, alarmes et priorité posées sur l'iPhone sont gardées.

## Rendez-vous de la note du jour

Une ligne « rdv dentiste jeudi 14h » (ou « Rendez-vous : … », « RDV: réunion 14:00-15h30 »,
« rdv banque vendredi de 10h à 12h ») devient une proposition « Rendez-vous », avec son jour (le
jour de la note s'il n'y en a pas) et ses heures, retouchables avant de valider. Validé, il va dans
la table `rendez_vous` puis dans l'agenda « Agenda » (app Calendrier) : 1 h par défaut, toute la
journée sans heure. Sens unique Jarvis → iPhone ; « Annuler » le retire aussi du Calendrier.

## Rappel du soir (21 h 45)

Chaque jour, la liste « Jarvis » de Rappels reçoit un rappel avec notification à 21 h 45 :
« Remplis ta journée dans Jarvis (5 champs vides) · demain : 14:00 Dentiste +2 ». Ses notes
listent les champs du journal encore vides, tout ce qui arrive le lendemain (rendez-vous, tâches,
devoirs et examens, séances de révision) et l'adresse de Jarvis (`JARVIS_URL`, secrets.env). Il
est mis à jour jusqu'à 21 h 45 ; coché, il n'est plus touché ; celui de la veille est retiré
(`src/services/soiree.py`).

## Rappels des routines

Le rappel d'une routine (page Automatisations) est posé dans la liste « Jarvis » dès le matin, avec
une alarme à l'heure dite : l'iPhone ne relève la liste que de temps en temps. Il est retiré si sa
condition n'est plus vraie (séance de sport notée) ou si la routine est mise en pause. Une réponse
de Claude ou un essai à la main sonne 15 minutes plus tard, le temps que l'iPhone relève la liste.
Tous sont effacés le surlendemain (`src/services/rappels.py`).

## Révisions : un plan qui suit ce que tu fais

Un plan de révisions est un fichier JSON dans `data/revisions/` (hors dépôt, il est personnel) :
des jours, chacun avec ses séances (`id`, `uv`, `titre`, `heures`), et `alias` si une UV a deux codes
(`{"RE10": "MA10"}`). Chaque matin à 6 h
(`src/services/journee.py`), Jarvis crée les séances du jour comme tâches (« AI03 · Fiche…
(1 h 30) », échéance le jour même), une seule fois. Elles apparaissent dans les tâches de Jarvis, le
widget, et la liste « École » de Rappels. Activé par le lanceur (`JARVIS_QUOTIDIEN=1`).

**Si une séance n'est pas faite**, elle ne s'empile pas : elle est retirée le lendemain, et les
créneaux restants du plan sont redistribués (`src/services/plan_revisions.py`), sans en ajouter et
en gardant les jours de repos. Les UV peu avancées et chargées en heures passent d'abord ; ce qui ne rentre plus est
affiché dans la page École. Les éléments de 30 min au plus ne sont pas redistribués.

**Ce qui compte comme fait** : les séances cochées, et ce que tu notes dans la page École ou dans la
discussion (« j'ai fait 1 h de MA10 hier »). Sans l'un ni l'autre, le chrono en domaine École compte
pour les UV citées dans le journal du jour ; s'il n'y en a pas, Jarvis demande laquelle c'était.

**Couvre-feu** : le plan du jour ne place aucune révision après 20 h 30 (« pas de révision après 21 h » dans la discussion pour changer).

## Planificateur : « Planifier ma journée »

**Chaque matin, tout seul** (`src/services/journee.py`, activé par le lanceur avec
`JARVIS_QUOTIDIEN=1`) : à partir de 6 h, ou dès que Jarvis démarre plus tard, la journée est
planifiée une fois si elle ne l'est pas encore, après la création des séances de révision. Les
sessions partent aussitôt dans le Calendrier. Un plan déjà fait ou retouché à la main (sessions
retirées comprises) n'est jamais refait automatiquement ; le bouton le refait à la demande, par
exemple après avoir ajouté des tâches dans la journée.

Le bouton (page Aujourd'hui, et page Objectifs avec la croix pour retirer une session) place les
tâches ouvertes dans les créneaux libres du jour (`src/services/planificateur.py`) :

- **Heures** : de 8 h (« rien avant midi » dans la discussion pour plus tard ; ou du prochain quart d'heure, pour aujourd'hui) à 22 h, sans les repas
  (12 h – 13 h, 19 h – 20 h), les rendez-vous du Calendrier et de la note du jour, ni les tâches
  à heure fixe ; 10 min de battement autour des rendez-vous et entre deux sessions.
- **Ordre** : en retard ou pour aujourd'hui, puis dans les 3 jours, les 14 jours, plus tard, sans
  date ; à urgence égale, la priorité. Les examens ne sont pas placés :
  leur heure (lue au besoin dans le titre, « Final MA10 14h ») bloque le plan, et les révisions de
  l'UV passent avant, dès 8 h s'il n'y a pas de place après le début du plan.
- **Durée** : celle de la tâche (« ~2h », « (1 h 30) » des révisions, « durée estimée » de la
  note du jour), sinon 30 min ; sessions de 25 min à 2 h. Une tâche trop longue pour un trou est coupée
  (1 h dans 50 min libres : 35 min, puis 25 min plus tard).
- **Calendrier** : chaque session devient un événement « ▸ titre » dans l'agenda « Agenda » à
  l'échange suivant (sens unique). Refaire le plan remplace les sessions pas encore commencées ;
  une session retirée n'est plus replacée ce jour-là. Un jour passé n'est pas replanifié.
- **Emploi du temps** : les cours des fichiers `.ics` du dossier
  `~/.config/jarvis/emploi-du-temps/` (hors dépôt, `JARVIS_EDT` pour un autre dossier) sont
  évités comme des rendez-vous (`src/services/emploi_du_temps.py`). Répétitions hebdomadaires
  comprises (`BYDAY`, `INTERVAL`, `UNTIL`, `COUNT`, `EXDATE`). Pour le mettre à jour : exporter le
  calendrier depuis l'iPhone et remplacer le fichier.
  Une séance déplacée, annulée ou changée de salle (par la discussion ou un mail, voir
  `docs/mails.md`) est notée dans la table `cours_modifies` et appliquée à la lecture ; le plan
  des jours touchés est refait.

## Installation (une fois)

```bash
R=~/.local/share/jarvis-radicale
python3 -m venv $R/venv && $R/venv/bin/pip install "radicale[bcrypt]==3.9.3"
mkdir -p ~/.config/jarvis $R/collections && chmod 700 ~/.config/jarvis
```

1. Mot de passe (utilisateur `tim`) dans `~/.config/jarvis/radicale-users` (bcrypt), et
   configuration `~/.config/jarvis/radicale.conf` :

   ```ini
   [server]
   hosts = 127.0.0.1:5232
   [auth]
   type = htpasswd
   htpasswd_filename = /home/<toi>/.config/jarvis/radicale-users
   htpasswd_encryption = bcrypt
   [rights]
   type = owner_only
   [storage]
   filesystem_folder = /home/<toi>/.local/share/jarvis-radicale/collections
   ```
2. Les mêmes identifiants dans `~/.config/jarvis/secrets.env` (`RADICALE_URL`,
   `RADICALE_USER`, `RADICALE_PASSWORD`, voir `secrets.env.example`).
3. Migration de la base : `python scripts/backup_db.py` puis `python main.py init-db`.
4. `scripts/jarvis-launch.sh stop` puis `serveur` : le lanceur démarre Radicale (port 5232) et
   active l'échange dans l'API (`JARVIS_AGENDA=1`). Jarvis crée la liste et l'agenda tout seul.
5. Accès depuis l'iPhone, dans le réseau Tailscale seulement :
   `tailscale serve --bg --https=8443 http://127.0.0.1:5232`.

## iPhone

Réglages → Apps → Calendrier → Comptes calendrier → Ajouter un compte → Autre →
**Ajouter un compte CalDAV** :

- Serveur : `<nom-du-pc>.<tailnet>.ts.net:8443`
- Nom d'utilisateur : `tim`
- Mot de passe : celui de `RADICALE_PASSWORD`

Puis activer **Calendriers** et **Rappels** pour ce compte. La liste « Jarvis » apparaît dans
Rappels, l'agenda « Agenda » dans Calendrier.

Dans les deux sens :

- un rendez-vous créé sur l'iPhone **dans le calendrier « Agenda »** apparaît dans Jarvis (page
  Objectifs, accueil, rappel du soir). Pour que ce soit automatique, choisir « Agenda » comme
  calendrier par défaut (Réglages → Apps → Calendrier → Calendrier par défaut) ;
- tâches, devoirs, examens et séances de révision sont des rappels datés : Calendrier les montre
  aussi si l'option « Afficher les rappels » est cochée dans la liste des calendriers.

Les calendriers iCloud (ou d'autres comptes) ne sont pas lus par Jarvis.

## Dans Jarvis : la page Objectifs

`/objectifs` montre l'agenda, en **semaine** (6 h – 22 h, rendez-vous et sessions du plan) ou en
**mois** : chaque case avec ses rendez-vous (vert), examens (rouge), devoirs (bleu) et tâches hors
objectif ; un jour choisi montre le détail et permet d'y ajouter une tâche. Sur téléphone, des
points à la place du texte. En dessous, les tâches (devoirs et examens de la page École compris,
avec le code de l'UV), puis les objectifs. `?vue=mois` ouvre le mois, `?date=AAAA-MM-JJ` un autre
jour. L'ancienne adresse `/agenda` y mène.

## Limites

- Le PC doit être allumé (et Tailscale actif sur l'iPhone) pour échanger. Sinon, l'iPhone garde
  sa copie et rattrape au retour.
- L'iPhone relève un compte CalDAV quand on ouvre Rappels ou Calendrier, ou selon le réglage
  « Nouvelles données » (pas de notification instantanée).
