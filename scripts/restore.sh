#!/usr/bin/env bash
# Restores a backup into an EMPTY database. Refuses a database that already has OpenAid tables.
# Usage: scripts/restore.sh <backup-file> <empty-db-url-or-name>
set -euo pipefail
if [ "$(psql --dbname="$2" -tAc "select count(*) from information_schema.tables where table_name='services'")" != "0" ]; then
  echo "refusing: target database already has OpenAid tables" >&2
  exit 1
fi
pg_restore --no-owner --no-privileges --exit-on-error --dbname="$2" "$1"
echo "restored into $2"
