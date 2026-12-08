#!/bin/sh
# Migrate, load the dataset for this mode, start the API, then open the public port last:
# Cloud Run treats an open port as "started" and throttles CPU after that.
set -e
cd /app/api
alembic upgrade head
if [ "${OPENAID_MODE:-demo}" = "demo" ]; then
  python -m openaid_api.cli import /app/data/demo.json
else
  python -m openaid_api.cli import /app/data/real.json
fi
uvicorn openaid_api.main:app --host 127.0.0.1 --port 8000 --no-server-header & api=$!
until python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=2)" 2>/dev/null; do
  kill -0 "$api" || exit 1
  sleep 1
done
cd /app/web
node node_modules/next/dist/bin/next start -H 0.0.0.0 -p "${PORT:-8080}" & web=$!
while kill -0 "$api" && kill -0 "$web"; do sleep 5; done 2>/dev/null
echo "an OpenAid process exited; stopping the container" >&2
exit 1
