#!/usr/bin/env bash
# Runs the site the fast way: a production build of the web app plus the API without auto-reload.
# Use this to browse or demo the site; use scripts/dev.sh only while editing code.
# Pages load in tens of milliseconds here instead of seconds, because nothing is compiled on request.
# API_PORT and WEB_PORT override the ports. SKIP_BUILD=1 reuses the last build.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Virtualenv scripts live in bin/ on Linux and macOS, Scripts/ on Windows (Git Bash).
BIN="$ROOT/.venv/bin"; [ -d "$ROOT/.venv/Scripts" ] && BIN="$ROOT/.venv/Scripts"
API_PORT="${API_PORT:-8000}"
# 127.0.0.1, not localhost: uvicorn listens on IPv4 only, and on Windows "localhost" tries IPv6 first and waits.
export API_ORIGIN="http://127.0.0.1:$API_PORT"
if [ "${SKIP_BUILD:-0}" != "1" ]; then
  echo "==> Building the web app (about a minute; SKIP_BUILD=1 skips this next time)"
  (cd "$ROOT/apps/web" && npm run build)
fi
trap 'kill 0' EXIT
(cd "$ROOT/apps/api" && "$BIN/uvicorn" openaid_api.main:app --port "$API_PORT") &
(cd "$ROOT/apps/web" && npm run start -- -p "${WEB_PORT:-3000}") &
echo "==> OpenAid: http://localhost:${WEB_PORT:-3000}"
wait
