#!/usr/bin/env bash
# =====================================================================
# jarvis-launch.sh — DÉMARRE JARVIS ET L'OUVRE DANS UNE FENÊTRE
# ---------------------------------------------------------------------
# Utilisé par l'icône Jarvis (~/.local/share/applications/jarvis.desktop).
#
#   jarvis-launch.sh           -> démarre les serveurs si besoin, ouvre Jarvis
#   jarvis-launch.sh serveur   -> démarre seulement les serveurs (sans fenêtre)
#   jarvis-launch.sh stop      -> arrête les serveurs
#
# Lancé depuis le dépôt de développement, il passe la main au vrai Jarvis (~/Jarvis, installé
# par scripts/mettre-a-jour.sh) : le code en cours de développement ne touche jamais la vraie base.
# Données : ~/.local/share/jarvis/ (base et plans de révision), hors de tout dépôt.
#
# Ports : 8521 API FastAPI, 8520 interface web Next.js,
#         5232 Radicale (agenda CalDAV, facultatif : voir docs/agenda.md).
# Journal des erreurs : $LOG_DIR/jarvis.log (page /logs de l'interface).
# Tout écoute seulement sur 127.0.0.1 : Jarvis n'est pas visible sur le réseau.
# Jeton API : lu dans web/.env.local (créé au premier lancement s'il manque).
# Prérequis une fois : cd web && npm install
# =====================================================================
set -euo pipefail
# Base, journaux et sauvegardes créés par Jarvis : lisibles par toi seul.
umask 077

DIR="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
PROD="${JARVIS_PROD:-$HOME/Jarvis}"
if [ -x "$PROD/scripts/jarvis-launch.sh" ] && [ "$(readlink -f "$PROD")" != "$DIR" ]; then
  exec "$PROD/scripts/jarvis-launch.sh" "$@"
fi
DONNEES="${JARVIS_DONNEES:-${XDG_DATA_HOME:-$HOME/.local/share}/jarvis}"
# Avant la première mise à jour (scripts/mettre-a-jour.sh), la base est encore dans db/.
if [ -z "${JARVIS_DB:-}" ] && [ -f "$DONNEES/jarvis.db" ]; then
  export JARVIS_DB="$DONNEES/jarvis.db"
  export JARVIS_REVISIONS="${JARVIS_REVISIONS:-$DONNEES/revisions}"
fi
LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/jarvis"
API_PORT=8521
WEB_PORT=8520
WEB="$DIR/web"
RADICALE_PORT=5232
RADICALE="${XDG_DATA_HOME:-$HOME/.local/share}/jarvis-radicale/venv/bin/radicale"
RADICALE_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/jarvis/radicale.conf"

listening() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
wait_port() { for _ in $(seq 1 "${2:-100}"); do listening "$1" && return 0; sleep 0.2; done; return 1; }
fail() { echo "$1" >&2; notify-send -i "$DIR/scripts/jarvis.png" "Jarvis" "$1" 2>/dev/null || true; return 1; }

# Jeton partagé API <-> interface web, gardé dans web/.env.local (ignoré par git).
load_token() {
  if [ ! -f "$WEB/.env.local" ]; then
    local tok; tok="$("$DIR/env/bin/python" -c 'import secrets;print(secrets.token_urlsafe(32))')"
    (umask 077; printf 'JARVIS_API_URL=http://127.0.0.1:%s\nJARVIS_API_TOKEN=%s\n' "$API_PORT" "$tok" >"$WEB/.env.local")
  fi
  JARVIS_API_TOKEN="$(sed -n 's/^JARVIS_API_TOKEN=//p' "$WEB/.env.local" | tail -1)"
  export JARVIS_API_TOKEN
}

start_api() {
  listening "$API_PORT" && return 0
  cd "$DIR"
  # Agenda : l'API échange ses tâches avec Radicale seulement si celui-ci est installé.
  if [ -x "$RADICALE" ] && [ -f "$RADICALE_CONF" ]; then export JARVIS_AGENDA=1; fi
  # Tâches quotidiennes (séances des plans de révisions, data/revisions/) : chaque jour.
  export JARVIS_QUOTIDIEN=1
  PYTHONPATH="$DIR" setsid nohup "$DIR/env/bin/uvicorn" src.api.main:app \
    --host 127.0.0.1 --port "$API_PORT" >>"$LOG_DIR/api.log" 2>&1 &
  echo $! >"$LOG_DIR/api.pid"
  wait_port "$API_PORT" || { fail "L'API n'a pas démarré. Voir $LOG_DIR/api.log et $LOG_DIR/jarvis.log"; return 1; }
  # Le port ouvert ne suffit pas : on attend une vraie réponse (jeton compris) avant d'ouvrir
  # la fenêtre, sinon la première page afficherait « API absente ».
  for _ in $(seq 1 50); do
    curl -fs --max-time 2 -H "Authorization: Bearer $JARVIS_API_TOKEN" \
      "http://127.0.0.1:$API_PORT/api/v1/config" >/dev/null 2>&1 && return 0
    sleep 0.2
  done
  fail "L'API ne répond pas. Voir $LOG_DIR/api.log et $LOG_DIR/jarvis.log"
}

start_web() {
  listening "$WEB_PORT" && return 0
  [ -d "$WEB/node_modules" ] || { fail "Interface web : lance d'abord « cd $WEB && npm install »."; return 1; }
  cd "$WEB"
  # Dossier de construction en service : `.next`, ou celui que scripts/mettre-a-jour.sh a préparé
  # avant d'arrêter Jarvis (nom écrit dans .dist-actif). Next le lit dans NEXT_DIST_DIR.
  local dist; dist="$(cat .dist-actif 2>/dev/null || echo .next)"
  export NEXT_DIST_DIR="$dist"
  # (Re)construit si la construction manque ou est plus vieille que les sources.
  if [ ! -f "$dist/BUILD_ID" ] || [ -n "$(find app components lib public package.json next.config.ts postcss.config.mjs .env.local -newer "$dist/BUILD_ID" 2>/dev/null | head -1)" ]; then
    npm run build >>"$LOG_DIR/web.log" 2>&1 || { fail "Construction de l'interface web échouée. Voir $LOG_DIR/web.log"; return 1; }
  fi
  setsid nohup npm run start >>"$LOG_DIR/web.log" 2>&1 &
  echo $! >"$LOG_DIR/web.pid"
  wait_port "$WEB_PORT" 150 || fail "L'interface web n'a pas démarré. Voir $LOG_DIR/web.log"
}

# Agenda (Radicale) : démarré seulement s'il est installé (docs/agenda.md).
start_radicale() {
  [ -x "$RADICALE" ] && [ -f "$RADICALE_CONF" ] || return 0
  listening "$RADICALE_PORT" && return 0
  setsid nohup "$RADICALE" --config "$RADICALE_CONF" >>"$LOG_DIR/radicale.log" 2>&1 &
  echo $! >"$LOG_DIR/radicale.pid"
  wait_port "$RADICALE_PORT" || fail "L'agenda (Radicale) n'a pas démarré. Voir $LOG_DIR/radicale.log"
}

stop_pid() {  # arrête le groupe de processus lancé avec setsid
  local f="$LOG_DIR/$1.pid"
  # Numéro périmé (processus déjà mort) : kill échoue, ce qui ne doit pas arrêter le script (set -e).
  if [ -f "$f" ]; then kill -- -"$(cat "$f")" 2>/dev/null || true; fi
  rm -f "$f"
}

liberer_port() {  # processus resté sur le port sans fichier .pid à jour (orphelin) : arrêté aussi
  listening "$1" || return 0
  fuser -k -TERM "$1/tcp" >/dev/null 2>&1 || true
  for _ in $(seq 1 25); do listening "$1" || return 0; sleep 0.2; done
  echo "Le port $1 est toujours occupé." >&2
}

start_all() {
  mkdir -p "$LOG_DIR"
  load_token
  start_radicale || true
  start_api || true
  start_web || true
}

open_window() {
  if command -v brave-browser >/dev/null; then
    # « localhost » (et pas 127.0.0.1) : la fenêtre a un nom distinct de celle
    # du Hub, donc le dock la range bien sous l'icône Jarvis.
    exec brave-browser --app="http://localhost:$WEB_PORT/"
  else
    exec xdg-open "http://127.0.0.1:$WEB_PORT/"
  fi
}

case "${1:-}" in
  serveur) start_all ;;
  stop)
    stop_pid web; stop_pid api; stop_pid radicale
    # Sans ça, une interface orpheline continuerait de servir l'ancien code après une mise à jour.
    liberer_port "$WEB_PORT"; liberer_port "$API_PORT"; liberer_port "$RADICALE_PORT"
    echo "Jarvis arrêté." ;;
  "") start_all; open_window ;;
  *) echo "Usage : $0 [serveur|stop]" >&2; exit 1 ;;
esac
