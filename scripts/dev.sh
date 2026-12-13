#!/usr/bin/env bash
# =====================================================================
# dev.sh — JARVIS DE DÉVELOPPEMENT, À CÔTÉ DU VRAI
# ---------------------------------------------------------------------
#   scripts/dev.sh          -> API 8531 (rechargée à chaque modification) et interface 8530
#                              (next dev), sur http://localhost:8530. Ctrl+C arrête les deux.
#   scripts/dev.sh copie    -> remplace la base de dev par une copie fraîche de la vraie.
#
# Le vrai Jarvis (~/Jarvis, ports 8520/8521) continue de tourner : rien ici ne touche sa base,
# son agenda ni son dossier Obsidian.
#   base      data/dev/jarvis.db (copie de la vraie, faite au premier lancement)
#   agenda    coupé (rien n'arrive dans Rappels ni Calendrier)
#   Obsidian  data/dev/obsidian
#   Claude    actif (JARVIS_IA=0 pour le couper)
# Les migrations de la branche en cours s'appliquent à la copie : c'est là qu'on les essaie.
# =====================================================================
set -euo pipefail
umask 077

DIR="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
DEV="$DIR/data/dev"
DONNEES="${JARVIS_DONNEES:-${XDG_DATA_HOME:-$HOME/.local/share}/jarvis}"
VRAIE_BASE="$DONNEES/jarvis.db"
API_PORT="${JARVIS_DEV_API_PORT:-8531}"
WEB_PORT="${JARVIS_DEV_WEB_PORT:-8530}"
PY="$DIR/env/bin/python"
TS_PORT="${JARVIS_DEV_TS_PORT:-8444}"   # https://<nom>.ts.net:8444 pour l'iPhone et l'iPad (tailscale serve, voir docs/installation.md)

copier() {
  mkdir -p "$DEV"
  rm -f "$DEV"/jarvis.db "$DEV"/jarvis.db-wal "$DEV"/jarvis.db-shm
  if [ -f "$VRAIE_BASE" ]; then
    # Copie cohérente même si le vrai Jarvis écrit en ce moment (API backup de SQLite).
    "$PY" -c 'import sqlite3,sys; s=sqlite3.connect(f"file:{sys.argv[1]}?mode=ro",uri=True); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.close()' \
      "$VRAIE_BASE" "$DEV/jarvis.db"
    rm -rf "$DEV/revisions"
    [ -d "$DONNEES/revisions" ] && cp -r "$DONNEES/revisions" "$DEV/revisions"
    echo "Base de dev : copie de $VRAIE_BASE"
  else
    echo "Pas de vraie base ($VRAIE_BASE) : base de dev neuve."
  fi
}

case "${1:-}" in
  copie) copier; exit 0 ;;
  "") ;;
  *) echo "Usage : $0 [copie]" >&2; exit 1 ;;
esac

[ -f "$DEV/jarvis.db" ] || copier
[ -d "$DIR/web/node_modules" ] || (cd "$DIR/web" && npm install)

export JARVIS_DB="$DEV/jarvis.db"
export JARVIS_API_TOKEN="jeton-dev"
export JARVIS_SAUVEGARDES="$DEV/sauvegardes"
export JARVIS_OBSIDIAN="$DEV/obsidian"
export JARVIS_REVISIONS="$DEV/revisions"
export JARVIS_ENV=dev
export JARVIS_WEB_URL="http://localhost:$WEB_PORT"   # raccourcis de /ecran (src/services/ecran.py)
unset JARVIS_AGENDA JARVIS_QUOTIDIEN
"$PY" "$DIR/main.py" init-db

# Nom Tailscale du PC (ex. pc.tailnet.ts.net) : autorise l'accès de dev depuis l'iPhone et l'iPad.
TS_NOM="$(tailscale status --json 2>/dev/null | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null || true)"
HOTES="127.0.0.1:$WEB_PORT,localhost:$WEB_PORT${TS_NOM:+,$TS_NOM:$TS_PORT}"

# Ctrl+C (ou l'arrêt de l'un des deux) arrête tout le groupe.
trap 'trap - EXIT INT TERM; kill 0 2>/dev/null' EXIT INT TERM
(cd "$DIR" && "$DIR/env/bin/uvicorn" src.api.main:app --host 127.0.0.1 --port "$API_PORT" \
  --reload --reload-dir src) &
(cd "$DIR/web" && NEXT_DIST_DIR=.next-dev JARVIS_API_URL="http://127.0.0.1:$API_PORT" \
  JARVIS_API_TOKEN="$JARVIS_API_TOKEN" JARVIS_HOTES="$HOTES" JARVIS_DEV_ORIGINE="$TS_NOM" \
  npx next dev -H 127.0.0.1 -p "$WEB_PORT") &
echo "Jarvis de dev : http://localhost:$WEB_PORT${TS_NOM:+  et https://$TS_NOM:$TS_PORT}  (Ctrl+C pour arrêter)"
wait -n
