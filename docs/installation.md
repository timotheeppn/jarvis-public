# Installation

Jarvis tourne sur un PC Linux : l'API Python (FastAPI, port 8521), l'interface Next.js (8520) et l'agenda Radicale (5232), tous sur 127.0.0.1, depuis un dossier à part (`~/Jarvis`) pour qu'on puisse développer sans le toucher. L'hébergement Docker n'est pas encore défini.

## Prérequis

- Python 3.12 (`.python-version`) et Node.js 22.
- Facultatif : la CLI `claude` connectée (note du jour, discussion, résumé de semaine), Tailscale (accès depuis l'iPhone et l'iPad).

## Premier lancement

```bash
python3 -m venv env && env/bin/pip install -r requirements.txt -r requirements-dev.txt
mkdir -p ~/.config/jarvis && cp secrets.env.example ~/.config/jarvis/secrets.env
chmod 600 ~/.config/jarvis/secrets.env    # puis remplir le fichier
(cd web && npm install)
scripts/mettre-a-jour.sh                      # installe le vrai Jarvis dans ~/Jarvis et le lance
```

## Le vrai Jarvis et le Jarvis de dev

| | Dossier | Ports | Données |
|---|---|---|---|
| Vrai Jarvis | `~/Jarvis` (`JARVIS_PROD`), toujours sur `origin/main` | 8520 / 8521, Radicale 5232 | `~/.local/share/jarvis/` (`JARVIS_DONNEES`) : `jarvis.db`, `revisions/` |
| Dev | le dépôt, branche en cours | 8530 / 8531 | `data/dev/` : copie de la vraie base, Obsidian de test, agenda coupé |
| Tests e2e | le dépôt | 8540 / 8541 | `data/e2e/`, recréé à chaque lancement |

- `scripts/dev.sh` lance le Jarvis de dev (rechargement automatique, badge « DEV ») ; `scripts/dev.sh copie` reprend une copie fraîche de la vraie base. Les migrations de la branche s'appliquent à la copie.
- Depuis l'iPhone ou l'iPad : `https://<nom-du-pc>.ts.net:8444` (installé une fois avec `tailscale serve --bg --https=8444 http://127.0.0.1:8530`). Ne répond que pendant que `scripts/dev.sh` tourne ; `dev.sh` lit le nom Tailscale du PC et l'autorise tout seul.
- `~/Jarvis` est une copie de travail git détachée du dépôt : ne jamais y modifier de fichier.
- Lancé depuis le dépôt, `scripts/jarvis-launch.sh` agit sur `~/Jarvis`.

| Commande | Effet |
|---|---|
| `scripts/jarvis-launch.sh` | démarre et ouvre le vrai Jarvis |
| `scripts/jarvis-launch.sh serveur` | démarre sans fenêtre |
| `scripts/jarvis-launch.sh stop` | arrête tout |

Le lanceur crée le jeton de l'API s'il manque (`~/Jarvis/web/.env.local`, repris du dépôt à la première installation) et démarre les trois services. Journaux : `~/.local/state/jarvis/` (api, web, radicale).

## Bande du ScreenPad

L'appli **ScreenPad** du centre d'applications (installée par `scripts/mettre-a-jour.sh`, clic droit : « Fermer la bande ») et `scripts/ecran.sh` ouvrent la page `/ecran` en plein écran sur le ScreenPad (écran tactile de 1920 × 515 sous l'écran principal), dans un profil Brave à part. `scripts/ecran.sh http://localhost:8530/ecran` l'ouvre sur le Jarvis de dev. Alt+F4 la ferme. Ses raccourcis (note, Jarvis, concentration, objectifs) s'ouvrent dans Brave sur l'écran principal.

## Réglages

Tous dans `~/.config/jarvis/secrets.env` (modèle : `secrets.env.example`) ou en variables d'environnement, qui l'emportent.

| Variable | Rôle |
|---|---|
| `JARVIS_API_TOKEN` | jeton partagé API ↔ interface (créé par le lanceur) |
| `RADICALE_URL`, `RADICALE_USER`, `RADICALE_PASSWORD` | agenda local ([agenda.md](agenda.md)) |
| `JARVIS_URL` | adresse de Jarvis depuis l'iPhone (rappel du soir) |
| `JARVIS_FUSEAU` | fuseau horaire, défaut `Europe/Paris` |
| `JARVIS_OBSIDIAN` | dossier Obsidian des discussions et résumés, défaut `~/Obsidian-prep/Jarvis` |
| `JARVIS_IA`, `JARVIS_CLAUDE` | `0` coupe Claude ; chemin du binaire `claude` |
| `JARVIS_HOTES` | noms d'hôte acceptés par l'interface (ex. le nom `.ts.net` de `tailscale serve`) |
| `JARVIS_DB`, `JARVIS_ENV_FILE` | autre base, autre fichier de secrets |

## PC éteint : la page « Jarvis est éteint »

Jarvis tourne sur le PC : PC éteint, en veille ou sans réseau, l'iPhone ne peut rien charger. Au lieu d'un écran vide, l'app installée affiche **« Jarvis est éteint »**, en deux parties : un **minuteur de concentration** et la **note du jour** (l'un au-dessus de l'autre sur iPhone, côte à côte sur iPad et PC).

- La note reste sur le téléphone (stockage du navigateur), avec le jour et l'heure où elle a été écrite. On peut en garder plusieurs, ou en supprimer une.
- Elle part dans la note du jour (de ce jour-là, à cette heure-là : la règle de la nuit s'applique) dès que Jarvis répond : la page réessaie toutes les 15 secondes et au retour au premier plan, et l'app l'envoie à chaque ouverture. Un bandeau le confirme ; une fois tout envoyé, la page Note s'ouvre.
- Il faut avoir ouvert Jarvis une fois, PC allumé, depuis la mise à jour : c'est là que le téléphone garde la page (service worker `web/public/sw.js`). Rien d'autre n'est gardé : les pages viennent toujours du PC, jamais d'une copie périmée.
- L'iPhone n'envoie rien en arrière-plan : app fermée, la note part à la prochaine ouverture.
- **Minuteur** : domaine (École, Pilote, Projet perso, Sport, Autre ; le dernier choix est retenu), Pomodoro de 25, 50 ou 90 min (pause de 5 min proposée à la fin) ou chrono libre ; Pause, Reprendre, Terminer, Annuler (deux touches). Plein écran (grands chiffres sur fond noir), bruit blanc généré par le téléphone, écran gardé allumé si le navigateur le permet, son de fin.
- Le temps se calcule depuis l'heure de début (pauses déduites) : il reste juste si l'app est fermée ou le téléphone verrouillé. Mais une page web ne peut pas sonner téléphone verrouillé : pour une alerte de fin, le minuteur Scriptable ([minuteur.md](minuteur.md)).
- Une séance finie (une minute au moins) attend sur le téléphone, puis part vers Jarvis comme les notes, **à sa vraie heure de début** : elle compte dans la concentration du jour, le journal et le Bilan. Un renvoi n'est jamais compté deux fois.
- Pendant une séance (ou sa pause), la page ne repart pas vers Jarvis quand il répond : un bandeau « Jarvis est de retour » le signale, et elle rend la main une fois la séance finie.

Fichiers : `web/public/sw.js`, `web/public/hors-ligne.html`, `web/public/notes-en-attente.js`, `web/public/seances-en-attente.js`, `web/components/HorsLigne.tsx`. Pas de service worker sur le Jarvis de dev (`next dev`).

## Mise à jour

Après la fusion d'une PR dans `main` :

```bash
scripts/mettre-a-jour.sh
```

Il récupère `origin/main` dans `~/Jarvis`, installe les dépendances, arrête Jarvis, sauvegarde la base, applique les migrations (`init-db`), met à jour l'icône et la sauvegarde du soir, puis relance. `init-db` refuse une base antérieure à la version 33 (migrations fusionnées en décembre 2026).

## Sauvegarde et restauration

`python3 scripts/backup_db.py --db ~/.local/share/jarvis/jarvis.db` fait une copie cohérente et vérifiée dans `~/.local/share/jarvis/sauvegardes/` (14 gardées ; `--db`, `--dest`, `--keep`). La page Système le fait aussi à la demande. Sauvegarde automatique chaque soir à 21 h, par un timer systemd utilisateur :

```bash
bash scripts/systemd/utilisateur/installer.sh
```

Restaurer :

```bash
scripts/jarvis-launch.sh stop
cd ~/.local/share/jarvis
mv jarvis.db jarvis.db.avant-restauration
rm -f jarvis.db-wal jarvis.db-shm
cp ~/.local/share/jarvis/sauvegardes/jarvis-AAAAMMJJ-HHMMSS.db jarvis.db
scripts/jarvis-launch.sh
```

## Dépannage

| Symptôme | Piste |
|---|---|
| L'interface affiche « API absente » | `~/.local/state/jarvis/api.log` ; relancer `scripts/jarvis-launch.sh` |
| `BaseTropAncienne` à `init-db` | base d'avant la version 33 : la migrer d'abord avec une version de Jarvis antérieure à la migration 034 |
| `database is locked` | une autre instance écrit en même temps |
| Claude ne répond pas | `claude` introuvable ou déconnecté : `JARVIS_CLAUDE`, ou `claude` dans un terminal |
