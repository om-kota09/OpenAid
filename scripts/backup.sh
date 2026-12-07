#!/usr/bin/env bash
# Logical backup of an OpenAid database (custom format). Usage: scripts/backup.sh <db-url-or-name> <out-file>
set -euo pipefail
pg_dump --format=custom --no-owner --no-privileges --dbname="$1" --file="$2"
echo "wrote $2 ($(du -h "$2" | cut -f1))"
