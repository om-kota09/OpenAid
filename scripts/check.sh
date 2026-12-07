#!/usr/bin/env bash
# Runs the same checks as CI, locally. Needs the database from scripts/setup.sh and an openaid_test database.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Virtualenv scripts live in bin/ on Linux and macOS, Scripts/ on Windows (Git Bash).
BIN="$ROOT/.venv/bin"; [ -d "$ROOT/.venv/Scripts" ] && BIN="$ROOT/.venv/Scripts"
cd "$ROOT/apps/api"
"$BIN/ruff" check . && "$BIN/ruff" format --check .
"$BIN/mypy" openaid_api
"$BIN/pytest" -q
"$BIN/python" -m openaid_api.export_openapi ../../packages/api-client/openapi.json
cd "$ROOT/apps/web"
npm run contracts >/dev/null
git -C "$ROOT" diff --exit-code -- packages/api-client
npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
echo "All checks passed. Browser journeys: (cd apps/web && npx playwright test)"
