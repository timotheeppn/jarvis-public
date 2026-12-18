#!/usr/bin/env bash
# =====================================================================
# sonde.sh — JARVIS RÉPOND-IL ? (toutes les 5 min, timer jarvis-sonde)
# ---------------------------------------------------------------------
# 1. L'API (/api/health) et l'interface répondent ? Sinon, relance ce qui manque
#    (scripts/jarvis-launch.sh serveur ne démarre que les morceaux arrêtés) et revérifie.
# 2. Les disques sont montés et ont de la place ? Alerte au-delà de JARVIS_DISQUE_MAX_PCT (90 % par défaut),
#    pour / et les dossiers de JARVIS_DISQUES (séparés par « : », ex. /mnt/ssd).
# 3. Prévient healthchecks.io (JARVIS_HEALTHCHECKS_URL, dans secrets.env) : ping de succès,
#    ou /fail avec le problème. PC éteint ou sonde arrêtée : plus de ping, healthchecks.io
#    prévient aussi. Sans URL, la sonde relance quand même, et note dans le journal.
#
# Pendant scripts/mettre-a-jour.sh (fichier maj-en-cours), la sonde ne relance rien.
# Arrêter Jarvis pour de bon : systemctl --user stop jarvis-sonde.timer, puis jarvis-launch.sh stop.
# =====================================================================
set -uo pipefail

DIR="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
SECRETS="${JARVIS_ENV_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/jarvis/secrets.env}"
LOG_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/jarvis"
API="${JARVIS_SONDE_API:-http://127.0.0.1:8521}"
WEB="${JARVIS_SONDE_WEB:-http://127.0.0.1:8520}"
LANCEUR="${JARVIS_SONDE_LANCEUR:-$DIR/scripts/jarvis-launch.sh}"  # remplacé dans les tests

# Réglage : environnement d'abord, puis secrets.env (dernière ligne gagnante).
reglage() {
  local valeur="${!1:-}"
  [ -n "$valeur" ] || valeur="$(sed -n "s/^$1=//p" "$SECRETS" 2>/dev/null | tail -1)"
  printf '%s' "$valeur"
}

URL="$(reglage JARVIS_HEALTHCHECKS_URL)"
MAX_PCT="$(reglage JARVIS_DISQUE_MAX_PCT)"; MAX_PCT="${MAX_PCT:-90}"
DISQUES="/:$(reglage JARVIS_DISQUES)"

repond() {
  curl -fs --max-time 5 "$API/api/health" >/dev/null || return 1
  # N'importe quel code < 500 : Next tourne (421 compris, si l'hôte local n'est pas dans JARVIS_HOTES).
  local code; code="$(curl -s -o /dev/null --max-time 15 -w '%{http_code}' "$WEB/" || true)"
  [ "$code" != "000" ] && [ "$code" -lt 500 ]
}

problemes=()
notes=()

maj="$LOG_DIR/maj-en-cours"
if [ -f "$maj" ] && [ -n "$(find "$maj" -mmin -30 2>/dev/null)" ]; then
  notes+=("mise à jour en cours")
elif ! repond; then
  "$LANCEUR" serveur >/dev/null 2>&1 || true
  if repond; then
    notes+=("Jarvis ne répondait pas : relancé")
  else
    problemes+=("Jarvis ne répond pas, même après une relance (voir $LOG_DIR)")
  fi
fi

IFS=':' read -ra liste <<<"$DISQUES"
for d in "${liste[@]}"; do
  [ -n "$d" ] || continue
  if ! mountpoint -q "$d"; then  # SSD débranché : son dossier vide existe encore
    problemes+=("disque non monté : $d")
    continue
  fi
  pct="$(df --output=pcent "$d" | tail -1 | tr -dc '0-9')"
  [ "${pct:-0}" -lt "$MAX_PCT" ] || problemes+=("disque $d plein à $pct %")
done

if [ "${#problemes[@]}" -gt 0 ]; then
  message="$(printf '%s ; ' "${problemes[@]}")"
  suffixe="/fail"
else
  message="ok${notes[*]:+ ; ${notes[*]}}"
  suffixe=""
fi
echo "Sonde : ${message% ; }"
[ -z "$URL" ] || curl -fsS -m 10 --retry 3 -o /dev/null --data-raw "${message% ; }" "$URL$suffixe" ||
  echo "Sonde : healthchecks.io injoignable" >&2
[ "${#problemes[@]}" -eq 0 ]
