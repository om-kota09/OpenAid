#!/usr/bin/env bash
# Idempotent local setup: Python and Node dependencies, database migrations, synthetic demo data.
# Requires: Python 3.11-3.13 (set PYTHON to pick one), Node 22+, and a reachable PostgreSQL 16 (see docs/OPERATIONS.md).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DB_URL="${OPENAID_DATABASE_URL:-postgresql+psycopg://openaid@localhost:5432/openaid}"

echo "==> Python environment"
[ -d "$ROOT/.venv" ] || "${PYTHON:-python3}" -m venv "$ROOT/.venv"
# Virtualenv scripts live in bin/ on Linux and macOS, Scripts/ on Windows (Git Bash).
BIN="$ROOT/.venv/bin"; [ -d "$ROOT/.venv/Scripts" ] && BIN="$ROOT/.venv/Scripts"
"$BIN/python" -m pip --version >/dev/null 2>&1 || "$BIN/python" -m ensurepip >/dev/null  # uv venvs ship without pip
"$BIN/python" -m pip install -q -r "$ROOT/apps/api/requirements.lock"
"$BIN/python" -m pip install -q --no-deps -e "$ROOT/apps/api"

echo "==> Web dependencies"
(cd "$ROOT/apps/web" && npm ci --silent)

echo "==> Database: $(echo "$DB_URL" | sed -E 's#//[^@]*@#//***@#')"
cd "$ROOT/apps/api"
OPENAID_DATABASE_URL="$DB_URL" "$BIN/alembic" upgrade head
OPENAID_DATABASE_URL="$DB_URL" "$BIN/python" -m openaid_api.cli import "$ROOT/data/fixtures/demo.json"

echo "==> Done. Start with scripts/dev.sh"
