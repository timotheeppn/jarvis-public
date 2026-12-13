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
# Étapes : récupère main, installe les dépendances, arrête Jarvis, sauvegarde la base,
# applique les migrations, met à jour l'icône et la sauvegarde du soir, relance Jarvis.
# =====================================================================
set -euo pipefail
umask 077

ICI="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DEPOT="$(cd "$(git -C "$ICI" rev-parse --path-format=absolute --git-common-dir)/.." && pwd)"
PROD="${JARVIS_PROD:-$HOME/Jarvis}"
DONNEES="${JARVIS_DONNEES:-${XDG_DATA_HOME:-$HOME/.local/share}/jarvis}"
BASE="$DONNEES/jarvis.db"

etape() { printf '\n== %s\n' "$1"; }

etape "Récupère origin/main"
git -C "$DEPOT" fetch -q origin main
if [ -e "$PROD/.git" ]; then
  if [ -n "$(git -C "$PROD" status --porcelain --untracked-files=no)" ]; then
    echo "$PROD contient des modifications : on ne développe pas dans le vrai Jarvis. Annulé." >&2
    exit 1
  fi
  git -C "$PROD" checkout -q --detach origin/main
else
  git -C "$DEPOT" worktree add -q --detach "$PROD" origin/main
fi
cd "$PROD"
echo "Version : $(git log -1 --format='%h %s')"

etape "Dépendances"
[ -x env/bin/python ] || python3 -m venv env
env/bin/pip install -q -r requirements.txt
(cd web && npm ci --silent --no-audit --no-fund)
# Jeton partagé avec l'interface et le widget iPhone : repris de l'installation précédente.
[ -f web/.env.local ] || [ ! -f "$DEPOT/web/.env.local" ] || cp "$DEPOT/web/.env.local" web/.env.local

etape "Arrêt, sauvegarde et migrations"
scripts/jarvis-launch.sh stop
mkdir -p "$DONNEES"
# Anciens noms hérités de DynaStasis (avant décembre 2026) : déplacés une seule fois, Jarvis arrêté.
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
if [ -d "$CONFIG/dynastasie" ] && [ ! -e "$CONFIG/jarvis" ]; then
  mv "$CONFIG/dynastasie" "$CONFIG/jarvis"
  [ ! -f "$CONFIG/jarvis/radicale.conf" ] || sed -i 's#/dynastasie/#/jarvis/#g' "$CONFIG/jarvis/radicale.conf"
  echo "Réglages déplacés vers $CONFIG/jarvis"
fi
if [ -f "$DONNEES/dynastasie.db" ] && [ ! -f "$BASE" ]; then
  for suffixe in "" -wal -shm; do
    [ ! -f "$DONNEES/dynastasie.db$suffixe" ] || mv "$DONNEES/dynastasie.db$suffixe" "$BASE$suffixe"
  done
  [ ! -f "$DONNEES/dynastasie.db.ancienne-copie-du-depot" ] ||
    mv "$DONNEES/dynastasie.db.ancienne-copie-du-depot" "$BASE.ancienne-copie-du-depot"
  echo "Base renommée : $BASE"
fi
ANCIENNES="${XDG_DATA_HOME:-$HOME/.local/share}/dynastasie/db-backups"
if [ -d "$ANCIENNES" ]; then
  mkdir -p "$DONNEES/sauvegardes"
  for f in "$ANCIENNES"/dynastasie-*.db; do
    [ -f "$f" ] && mv -n "$f" "$DONNEES/sauvegardes/jarvis-${f##*/dynastasie-}"
  done
  rmdir "$ANCIENNES" "$(dirname "$ANCIENNES")" 2>/dev/null || true
  echo "Sauvegardes déplacées vers $DONNEES/sauvegardes"
fi
[ -f "$BASE" ] || [ ! -f "$DEPOT/db/dynastasie.db" ] || mv "$DEPOT/db/dynastasie.db" "$DEPOT/db/jarvis.db"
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
[ -f "$BASE" ] && python3 scripts/backup_db.py --db "$BASE" --keep 14
JARVIS_DB="$BASE" env/bin/python main.py init-db

etape "Icône et sauvegarde du soir"
mkdir -p "$HOME/.local/share/applications"
sed "s|@DIR@|$PROD|g" scripts/jarvis.desktop.in >"$HOME/.local/share/applications/jarvis.desktop"
sed "s|@DIR@|$PROD|g" scripts/screenpad.desktop.in >"$HOME/.local/share/applications/jarvis-screenpad.desktop"
bash scripts/systemd/utilisateur/installer.sh >/dev/null

etape "Relance"
scripts/jarvis-launch.sh serveur
echo "Jarvis est à jour."
