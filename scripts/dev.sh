#!/usr/bin/env bash
# Starts the API on :8000 and the web app on :3000 with live reload, for editing code. Ctrl+C stops both.
# Pages compile on first visit here, so they are slow; scripts/start.sh is much faster for browsing.
# API_PORT and WEB_PORT override the ports (for example when 8000 is taken).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
trap 'kill 0' EXIT
# Virtualenv scripts live in bin/ on Linux and macOS, Scripts/ on Windows (Git Bash).
BIN="$ROOT/.venv/bin"; [ -d "$ROOT/.venv/Scripts" ] && BIN="$ROOT/.venv/Scripts"
API_PORT="${API_PORT:-8000}"
(cd "$ROOT/apps/api" && "$BIN/uvicorn" openaid_api.main:app --port "$API_PORT" --reload) &
# 127.0.0.1, not localhost: uvicorn listens on IPv4 only, and on Windows "localhost" tries IPv6 first and waits.
(cd "$ROOT/apps/web" && API_ORIGIN="http://127.0.0.1:$API_PORT" npm run dev -- -p "${WEB_PORT:-3000}") &
wait
