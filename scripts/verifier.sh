#!/usr/bin/env bash
# =====================================================================
# verifier.sh — LES CONTRÔLES DE LA CI, EN LOCAL
# ---------------------------------------------------------------------
#   scripts/verifier.sh          lint, code mort, tests Python, types et tests unitaires web
#   scripts/verifier.sh --e2e    en plus, les tests e2e Playwright (plus long)
#
# Lancé aussi avant chaque push par le hook .githooks/pre-push (installé une fois avec
# `git config core.hooksPath .githooks`). Sert de filet quand la CI GitHub ne tourne pas :
# une PR ne se fusionne que si ce script est vert.
# =====================================================================
set -euo pipefail

DEPOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$DEPOT"
PY="$DEPOT/env/bin"

etape() { printf '\n== %s\n' "$1"; }

etape "Lint et format (ruff)"
"$PY/ruff" check src scripts main.py tests
"$PY/ruff" format --check src scripts main.py tests

etape "Code mort (vulture)"
"$PY/vulture" src main.py --min-confidence 80

etape "Tests Python"
"$PY/python" -m pytest -q

etape "Types et tests unitaires web"
(cd web && npm run --silent typecheck && npm run --silent test:unit)

if [ "${1:-}" = "--e2e" ]; then
  etape "Tests e2e"
  (cd web && PYTHON="$PY/python" npx playwright test --trace off)
fi

printf '\nTout est vert.\n'
