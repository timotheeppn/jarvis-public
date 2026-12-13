#!/usr/bin/env bash
# Installe la sauvegarde du soir de Jarvis comme timer systemd UTILISATEUR (sans sudo).
# usage : bash scripts/systemd/utilisateur/installer.sh
# Sans « loginctl enable-linger », le timer ne tourne que pendant une session ouverte ;
# Persistent=true rattrape alors la sauvegarde manquée à la connexion suivante.
set -euo pipefail
ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEPOT="$(cd "$ICI/../../.." && pwd)"
CIBLE="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$CIBLE"
BASE="${JARVIS_DONNEES:-${XDG_DATA_HOME:-$HOME/.local/share}/jarvis}/jarvis.db"
[ -f "$BASE" ] || BASE="$DEPOT/db/jarvis.db"
sed -e "s|__WORKDIR__|$DEPOT|g" -e "s|__BASE__|$BASE|g" "$ICI/jarvis-sauvegarde.service" > "$CIBLE/jarvis-sauvegarde.service"
cp "$ICI/jarvis-sauvegarde.timer" "$CIBLE/jarvis-sauvegarde.timer"
systemctl --user daemon-reload
systemctl --user enable --now jarvis-sauvegarde.timer
systemctl --user list-timers jarvis-sauvegarde.timer --no-pager
