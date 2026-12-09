#!/bin/sh
# One image, two jobs:
#   start.sh setup   migrate the database and load this mode's dataset, then exit. deploy.sh runs
#                    it once per deploy as a Cloud Run job, so a new instance does not repeat it.
#   start.sh         start the API and the web app side by side. Cloud Run sends no traffic until
#                    its startup check, GET /api/health/ready on the public port, passes through the
#                    web app to the API (deploy.sh). OPENAID_BOOT_SETUP=1 runs the setup first, for
#                    hosts that have no separate setup step.
set -e
setup() {
  cd /app/api
  alembic upgrade head
  if [ "${OPENAID_MODE:-demo}" = "demo" ]; then
    python -m openaid_api.cli import /app/data/demo.json
  else
    python -m openaid_api.cli import /app/data/real.json
  fi
}
if [ "${1:-}" = "setup" ]; then
  setup
  exit 0
fi
if [ "${OPENAID_BOOT_SETUP:-0}" = "1" ]; then
  setup
fi
echo "start.sh: starting the API and the web app"
cd /app/api
uvicorn openaid_api.main:app --host 127.0.0.1 --port 8000 --no-server-header & api=$!
cd /app/web
node node_modules/next/dist/bin/next start -H 0.0.0.0 -p "${PORT:-8080}" & web=$!
while kill -0 "$api" && kill -0 "$web"; do sleep 5; done 2>/dev/null
echo "an OpenAid process exited; stopping the container" >&2
exit 1
