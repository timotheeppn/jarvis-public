#!/usr/bin/env bash
# =====================================================================
# mettre-a-jour.sh — INSTALLE OU MET À JOUR LE JARVIS DE TOUS LES JOURS
# ---------------------------------------------------------------------
#   scripts/mettre-a-jour.sh        (après la fusion d'une PR dans main)
#
# Le vrai Jarvis vit dans un dossier à part (~/Jarvis, ou JARVIS_PROD), toujours sur la
# dernière version de origin/main : on peut développer, changer de branche et lancer les
# tests dans le dépôt sans jamais le toucher. Ses données sont hors de tout dépôt :
#   ~/.local/share/jarvis/jarvis.db et revisions/   (ou JARVIS_DONNEES)
#
# Étapes : récupère main, installe les dépendances, construit l'interface pendant que Jarvis
# tourne encore (dans un 2e dossier, .next ou .next-b), arrête Jarvis, sauvegarde la base,
# applique les migrations, met à jour l'icône et la sauvegarde du soir, relance Jarvis et vérifie
# qu'il répond.
#
# Retour arrière automatique : si une étape échoue après l'arrêt, ou si Jarvis ne répond pas
# après la relance, on revient au commit d'avant, à la base sauvegardée juste avant les
# migrations et à l'ancienne interface, puis on relance. Une construction ratée, elle, ne coupe
# jamais Jarvis : on revient au code d'avant sans l'avoir arrêté.
# =====================================================================
set -Eeuo pipefail
umask 077

ICI="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DEPOT="$(cd "$(git -C "$ICI" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"
PROD="${JARVIS_PROD:-$HOME/Jarvis}"
DONNEES="${JARVIS_DONNEES:-${XDG_DATA_HOME:-$HOME/.local/share}/jarvis}"
BASE="$DONNEES/jarvis.db"

etape() { printf '\n== %s\n' "$1"; }

etape "Récupère origin/main"
git -C "$DEPOT" fetch -q origin main
PRECEDENTE=""  # commit en service avant la mise à jour : la cible du retour arrière
if [ -e "$PROD/.git" ]; then
  if [ -n "$(git -C "$PROD" status --porcelain --untracked-files=no)" ]; then
    echo "$PROD contient des modifications : on ne développe pas dans le vrai Jarvis. Annulé." >&2
    exit 1
  fi
  PRECEDENTE="$(git -C "$PROD" rev-parse HEAD)"
  git -C "$PROD" checkout -q --detach origin/main
else
  git -C "$DEPOT" worktree add -q --detach "$PROD" origin/main
fi
cd "$PROD"
echo "Version : $(git log -1 --format='%h %s')${PRECEDENTE:+ (avant : ${PRECEDENTE:0:7})}"

dependances() {
  [ -x env/bin/python ] || python3 -m venv env
  env/bin/pip install -q -r requirements.txt
  (cd web && npm ci --silent --no-audit --no-fund)
}

# Retour au code d'avant, avec ses dépendances (sans toucher à la base ni relancer).
revenir_au_code() {
  [ -n "$PRECEDENTE" ] || return 0
  echo "Retour au code d'avant (${PRECEDENTE:0:7})." >&2
  git -C "$PROD" checkout -q --detach "$PRECEDENTE"
  dependances || true
}

etape "Dépendances"
dependances
# Jeton partagé avec l'interface et le widget iPhone : repris de l'installation précédente.
[ -f web/.env.local ] || [ ! -f "$DEPOT/web/.env.local" ] || cp "$DEPOT/web/.env.local" web/.env.local

etape "Construction de l'interface (Jarvis tourne encore)"
# Deux dossiers en alternance : celui en service reste intact, la nouvelle version se construit
# dans l'autre. Next inscrit le nom du dossier dans ce qu'il construit : on ne peut pas renommer.
# `npm run build` efface les types générés des deux dossiers : tsconfig.json les lit, et une page
# supprimée depuis ferait échouer la construction. Ils ne servent pas au Jarvis qui tourne.
ACTIF="$(cat web/.dist-actif 2>/dev/null || echo .next)"
if [ "$ACTIF" = ".next" ]; then NOUVEAU=".next-b"; else NOUVEAU=".next"; fi
LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/jarvis"
mkdir -p "$LOG_DIR"
if ! (cd web && rm -rf "$NOUVEAU" && NEXT_DIST_DIR="$NOUVEAU" npm run build) >>"$LOG_DIR/web.log" 2>&1; then
  echo "Construction de l'interface échouée (voir $LOG_DIR/web.log). Jarvis n'a pas été arrêté." >&2
  revenir_au_code
  exit 1
fi

etape "Arrêt, sauvegarde et migrations"
SAUVEGARDE=""  # copie de la base faite juste avant les migrations
retour_arriere() {
  trap - ERR
  echo "Échec de la mise à jour : retour arrière." >&2
  scripts/jarvis-launch.sh stop || true
  if [ -n "$SAUVEGARDE" ] && [ -f "$SAUVEGARDE" ]; then
    mv "$BASE" "$BASE.echec-maj-$(date +%Y%m%d-%H%M%S)"
    rm -f "$BASE-wal" "$BASE-shm"
    cp "$SAUVEGARDE" "$BASE"
    echo "Base remise à son état d'avant ($SAUVEGARDE)." >&2
  fi
  echo "$ACTIF" >web/.dist-actif
  revenir_au_code
  scripts/jarvis-launch.sh serveur || true
  echo "Jarvis relancé sur la version d'avant. Rien n'est perdu ; voir $LOG_DIR/web.log et api.log." >&2
  exit 1
}
trap retour_arriere ERR
# Jarvis arrêté exprès : la sonde (scripts/sonde.sh) ne doit pas le relancer en plein milieu.
touch "$LOG_DIR/maj-en-cours"
trap 'rm -f "$LOG_DIR/maj-en-cours"' EXIT
scripts/jarvis-launch.sh stop
mkdir -p "$DONNEES"
# Première installation : la base et les plans de révision quittent le dépôt de développement.
if [ ! -f "$BASE" ] && [ -f "$DEPOT/db/jarvis.db" ]; then
  env/bin/python -c 'import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.close()' \
    "$DEPOT/db/jarvis.db" "$BASE"
  # L'ancienne copie sort aussi du dépôt : un fichier de base ne doit jamais pouvoir être commité.
  mv "$DEPOT/db/jarvis.db" "$DONNEES/jarvis.db.ancienne-copie-du-depot"
  rm -f "$DEPOT/db/jarvis.db-wal" "$DEPOT/db/jarvis.db-shm"
  echo "Base déplacée vers $BASE (ancienne copie : $DONNEES/jarvis.db.ancienne-copie-du-depot)"
fi
if [ ! -d "$DONNEES/revisions" ] && [ -d "$DEPOT/data/revisions" ]; then
  cp -r "$DEPOT/data/revisions" "$DONNEES/revisions"
fi
if [ -f "$BASE" ]; then
  SAUVEGARDE="$(python3 scripts/backup_db.py --db "$BASE" --keep 14 | sed -n 's/^Sauvegarde : \(.*\.db\) (.*/\1/p')"
  echo "Sauvegarde : $SAUVEGARDE"
fi
JARVIS_DB="$BASE" env/bin/python main.py init-db

etape "Icône et sauvegarde du soir"
mkdir -p "$HOME/.local/share/applications"
sed "s|@DIR@|$PROD|g" scripts/jarvis.desktop.in >"$HOME/.local/share/applications/jarvis.desktop"
bash scripts/systemd/utilisateur/installer.sh >/dev/null

etape "Relance"
echo "$NOUVEAU" >web/.dist-actif
scripts/jarvis-launch.sh serveur
# Jarvis doit vraiment répondre : l'API sur sa sonde, l'interface par n'importe quel code < 500
# (421 compris : l'hôte local n'est pas forcément dans JARVIS_HOTES, mais Next tourne).
curl -fs --max-time 5 "http://127.0.0.1:8521/api/health" >/dev/null
code=000
for _ in $(seq 1 12); do
  code="$(curl -s -o /dev/null --max-time 10 -w '%{http_code}' "http://127.0.0.1:8520/" || true)"
  [ "$code" = "000" ] || break
  sleep 5
done
[ "$code" != "000" ]
[ "$code" -lt 500 ]
trap - ERR
echo "Jarvis est à jour."
