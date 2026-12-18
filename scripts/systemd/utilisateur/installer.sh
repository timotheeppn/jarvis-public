#!/usr/bin/env bash
# Installe les timers systemd UTILISATEUR de Jarvis (sans sudo) : la sauvegarde du soir et la
# sonde toutes les 5 min (relance, place disque, healthchecks.io : scripts/sonde.sh).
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
sed -e "s|__WORKDIR__|$DEPOT|g" "$ICI/jarvis-sonde.service" > "$CIBLE/jarvis-sonde.service"
cp "$ICI/jarvis-sonde.timer" "$CIBLE/jarvis-sonde.timer"
systemctl --user daemon-reload
systemctl --user enable --now jarvis-sauvegarde.timer jarvis-sonde.timer
systemctl --user list-timers jarvis-sauvegarde.timer jarvis-sonde.timer --no-pager
