#!/usr/bin/env bash
# =====================================================================
# ecran.sh — OUVRE LA BANDE /ecran DE JARVIS SUR LE SCREENPAD
# ---------------------------------------------------------------------
#   scripts/ecran.sh [adresse]     (défaut : http://localhost:8520/ecran, le vrai Jarvis)
#   scripts/ecran.sh http://localhost:8530/ecran   (Jarvis de dev)
#   scripts/ecran.sh fermer        ferme la bande
# Appli « ScreenPad » du centre d'applications : scripts/screenpad.desktop.in (installée par
# scripts/mettre-a-jour.sh). Déjà ouverte, la bande n'est pas ouverte une seconde fois.
#
# Le ScreenPad est un écran tactile de 1920 × 515 sous l'écran principal. GNOME (Wayland) ne
# laisse pas une application choisir son écran : Brave est lancé en X11 (XWayland) et en mode
# kiosque, position et taille du ScreenPad : il s'y met en plein écran (vérifié sur l'UX482).
# Profil à part, pour que ces réglages s'appliquent même si Brave est déjà ouvert.
# Fermer la bande : Alt+F4 quand elle a le focus, ou « Fermer la bande » (clic droit sur l'icône).
# =====================================================================
set -euo pipefail

PROFIL="${XDG_CONFIG_HOME:-$HOME/.config}/jarvis-ecran"
if [ "${1:-}" = fermer ]; then
  pkill -f -- "--user-data-dir=$PROFIL" || true
  exit 0
fi
# Une seule bande : si ce profil tourne déjà, rien à faire.
if pgrep -f -- "--user-data-dir=$PROFIL" >/dev/null; then
  exit 0
fi
URL="${1:-http://localhost:8520/ecran}"

# Position du ScreenPad (« 1920x515+0+1080 ») d'après xrandr ; repli : sous un écran 1080p.
GEOM="$(xrandr --query 2>/dev/null | awk '/ connected/ {for (i = 1; i <= NF; i++) if ($i ~ /^[0-9]+x515\+[0-9]+\+[0-9]+$/) print $i}' | head -1)"
GEOM="${GEOM:-1920x515+0+1080}"
IFS='x+' read -r L H X Y <<<"$GEOM"

exec brave-browser --user-data-dir="$PROFIL" --ozone-platform=x11 --no-first-run --kiosk \
  --app="$URL" --window-position="$X,$Y" --window-size="$L,$H"
