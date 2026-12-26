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

Sur le PC qui a le ScreenPad (écran tactile sous l'écran principal, ZenBook Duo), que Jarvis y tourne ou soit sur un serveur :

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-webkit-6.0   # souvent déjà là sous GNOME
scripts/screenpad.py installer https://<serveur>.<tailnet>.ts.net   # sans adresse : http://localhost:8520
```

L'appli **ScreenPad** apparaît dans le centre d'applications (clic droit : « Fermer la bande »). Elle est copiée dans `~/.local/share/jarvis-screenpad` : relancer la commande pour la mettre à jour ou changer d'adresse. `scripts/screenpad.py http://localhost:8530` ouvre la bande sur le Jarvis de dev. Les raccourcis s'ouvrent dans Brave (sinon le navigateur par défaut), sur l'écran principal.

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
- Le temps se calcule depuis l'heure de début (pauses déduites) : il reste juste si l'app est fermée ou le téléphone verrouillé. Une page web ne peut pas sonner téléphone verrouillé : pas d'alerte de fin dans ce cas.
- Une séance finie (une minute au moins) attend sur le téléphone, puis part vers Jarvis comme les notes, **à sa vraie heure de début** : elle compte dans la concentration du jour, le journal et le Bilan. Un renvoi n'est jamais compté deux fois.
- Pendant une séance (ou sa pause), la page ne repart pas vers Jarvis quand il répond : un bandeau « Jarvis est de retour » le signale, et elle rend la main une fois la séance finie.

Fichiers : `web/public/sw.js`, `web/public/hors-ligne.html`, `web/public/notes-en-attente.js`, `web/public/seances-en-attente.js`, `web/components/HorsLigne.tsx`. Pas de service worker sur le Jarvis de dev (`next dev`).

## Dictée sur un PC plus puissant

Le petit serveur de Jarvis transcrit avec Whisper `base`. Un PC plus puissant (le Zenbook) peut le faire avec un gros modèle quand il est allumé ; sinon le serveur reprend la main.

Sur le PC puissant, dans ce dépôt (avec `env/` installé), un service utilisateur `~/.config/systemd/user/jarvis-dictee.service` :

```ini
[Unit]
Description=Jarvis — dictée distante (Whisper)
After=network-online.target

[Service]
WorkingDirectory=%h/Projets/jarvis
Environment=DICTEE_MODELE=large-v3-turbo DICTEE_COEURS=4 DICTEE_LIBERER_APRES=15
EnvironmentFile=%h/.config/jarvis/secrets.env
ExecStart=%h/Projets/jarvis/env/bin/uvicorn src.api.dictee_distante:app --host <ip tailscale du PC> --port 8590
Restart=on-failure

[Install]
WantedBy=default.target
```

puis `systemctl --user enable --now jarvis-dictee`. Sur les deux PC, dans `~/.config/jarvis/secrets.env`, le même `DICTEE_JETON=<jeton>` ; sur le serveur, en plus, `DICTEE_DISTANT=http://<nom tailscale du PC>:8590`, puis relancer Jarvis (`systemctl --user restart jarvis`).

## CI sur le Zenbook

Les workflows (`ci.yml`, `web.yml`) tournent sur un runner GitHub Actions auto-hébergé sur le Zenbook (label `jarvis-zenbook`), enregistré pour le seul dépôt privé : jamais sur un dépôt public, où n'importe qui pourrait lui faire exécuter du code. Ils ne se lancent que sur les pull requests (pas au push sur `main` : la PR fusionnée a déjà été testée), et seulement quand le Zenbook est allumé, **sur secteur et avec 60 % de batterie au moins** (même sans session ouverte) ; sinon les runs attendent.

Installation (une fois) : télécharger le runner Linux x64 depuis les releases de `actions/runner` dans `~/actions-runner-jarvis`, puis

```bash
./config.sh --unattended --url https://github.com/<compte>/jarvis --token <jeton d'enregistrement> --name zenbook --labels jarvis-zenbook --no-default-labels
```

et un service utilisateur `~/.config/systemd/user/jarvis-runner.service` (`ExecStart=%h/actions-runner-jarvis/run.sh`, `Restart=always`, `Nice=10`, `Environment=RUNNER_MANUALLY_TRAP_SIG=1`, `KillMode=mixed`, `SuccessExitStatus=130 143`), avec `ConditionACPower=true`, activé par `systemctl --user enable --now jarvis-runner`. Il démarre au démarrage du PC grâce à `loginctl enable-linger`. La variable `RUNNER_MANUALLY_TRAP_SIG` fait transmettre l'arrêt par `run.sh` : sans elle, un ancien exemplaire reste en marche et GitHub refuse le suivant (« A session for this runner already exists »). Un minuteur `jarvis-runner-secteur.timer` vérifie chaque minute l'alimentation (`systemd-ac-power`) et la charge (`/sys/class/power_supply/BAT*/capacity`) : sur secteur avec 60 % au moins, il démarre le runner ; sinon, il l'arrête, mais seulement entre deux travaux (aucun `Runner.Worker` en cours). Son service `jarvis-runner-secteur.service` (`Type=oneshot`) lance :

```sh
if systemd-ac-power && [ "$$(cat /sys/class/power_supply/BAT*/capacity | head -1)" -ge 60 ]; then systemctl --user start jarvis-runner.service
elif ! pgrep -f "%h/actions-runner-jarvis/bin/Runner.Worker" >/dev/null; then systemctl --user stop jarvis-runner.service; fi
```

Le minuteur (`OnBootSec=1min`, `OnUnitActiveSec=1min`) s'active par `systemctl --user enable --now jarvis-runner-secteur.timer`. Il faut `python3.12` (version de `.python-version`) et Node 22 sur le PC ; les navigateurs de Playwright s'installent sans `--with-deps` (pas de `sudo`).

## Mise à jour

Après la fusion d'une PR dans `main` :

```bash
scripts/mettre-a-jour.sh
```

Il récupère `origin/main` dans `~/Jarvis` et installe les dépendances. Il construit ensuite l'interface **pendant que Jarvis tourne encore**, dans un 2e dossier (`web/.next` et `web/.next-b` en alternance ; celui en service est noté dans `web/.dist-actif`). Puis il arrête Jarvis, sauvegarde la base, applique les migrations (`init-db`), met à jour l'icône et la sauvegarde du soir, relance, et vérifie que l'API et l'interface répondent. `init-db` refuse une base antérieure à la version 33 (migrations fusionnées en décembre 2026).

**Retour arrière automatique.** Si la construction échoue, Jarvis n'est pas arrêté : le script revient au code d'avant et s'arrête. Si une étape échoue après l'arrêt (migration, relance) ou si Jarvis ne répond pas, il remet la base sauvegardée juste avant (la base en échec est gardée en `jarvis.db.echec-maj-…`), revient au commit d'avant et à l'ancienne interface, puis relance.

## Vérifier avant de pousser

```bash
scripts/verifier.sh          # ruff, vulture, pytest, types et tests unitaires web
scripts/verifier.sh --e2e    # plus les tests e2e
git config core.hooksPath .githooks   # une fois par clone : verifier.sh avant chaque push
```

Ce sont les contrôles de la CI GitHub. Ils servent de filet quand elle ne tourne pas : une PR ne se fusionne que si `verifier.sh` est vert.

## Surveillance

Toutes les 5 minutes, la sonde (`scripts/sonde.sh`, timer systemd utilisateur `jarvis-sonde`, installé par `installer.sh` avec la sauvegarde) vérifie que l'API et l'interface répondent. Si ce n'est pas le cas, elle relance ce qui manque (`jarvis-launch.sh serveur`). Elle vérifie aussi que `/` et les disques de `JARVIS_DISQUES` sont montés et remplis à moins de `JARVIS_DISQUE_MAX_PCT` % (90 par défaut). Elle prévient ensuite healthchecks.io (`JARVIS_HEALTHCHECKS_URL`) : un ping si tout va bien, ou `/fail` avec le problème. Si le PC est éteint, healthchecks.io ne reçoit plus rien et envoie aussi un mail.

Pendant `mettre-a-jour.sh`, la sonde ne relance rien. Pour arrêter Jarvis pour de bon : `systemctl --user stop jarvis-sonde.timer`, puis `scripts/jarvis-launch.sh stop`.

## Sauvegarde et restauration

`python3 scripts/backup_db.py --db ~/.local/share/jarvis/jarvis.db` fait une copie cohérente et vérifiée de la base dans `~/.local/share/jarvis/sauvegardes/` (14 gardées ; `--db`, `--dest`, `--keep`). La page Système le fait aussi à la demande.

La sauvegarde automatique, chaque soir à 21 h (timer systemd utilisateur), fait en plus :
- `--fichiers` : une archive `jarvis-fichiers-AAAAMMJJ-HHMMSS.tar.gz` de ce que la base ne contient pas : le dossier des données (méthode, plans de révision…, sans la base, ses sauvegardes ni les dictées), les réglages `~/.config/jarvis/` (secrets compris, d'où les droits 600) et les agendas de Radicale ;
- une copie des deux fichiers dans `JARVIS_SAUVEGARDES_COPIE` (dans `secrets.env`), sur un autre disque, par exemple le SSD. Même rotation.

```bash
bash scripts/systemd/utilisateur/installer.sh
```

Les sauvegardes restent sur le PC de Jarvis (deux disques). Un vol ou un incendie les emporterait avec lui : c'est un choix.

Restaurer la base :

```bash
scripts/jarvis-launch.sh stop
cd ~/.local/share/jarvis
mv jarvis.db jarvis.db.avant-restauration
rm -f jarvis.db-wal jarvis.db-shm
cp ~/.local/share/jarvis/sauvegardes/jarvis-AAAAMMJJ-HHMMSS.db jarvis.db
scripts/jarvis-launch.sh
```

Restaurer les fichiers (à côté, pour comparer avant de remplacer) :

```bash
mkdir /tmp/restauration && tar xzf ~/.local/share/jarvis/sauvegardes/jarvis-fichiers-AAAAMMJJ-HHMMSS.tar.gz -C /tmp/restauration
ls /tmp/restauration   # donnees/  reglages/  radicale/
```

## Dépannage

| Symptôme | Piste |
|---|---|
| L'interface affiche « API absente » | `~/.local/state/jarvis/api.log` ; relancer `scripts/jarvis-launch.sh` |
| `BaseTropAncienne` à `init-db` | base d'avant la version 33 : la migrer d'abord avec une version de Jarvis antérieure à la migration 034 |
| `database is locked` | une autre instance écrit en même temps |
| Claude ne répond pas | `claude` introuvable ou déconnecté : `JARVIS_CLAUDE`, ou `claude` dans un terminal |
