#!/usr/bin/env bash
# Smoke test for a running staging preview.
#   STAGING_URL=http://localhost:3000 STAGING_BASIC_AUTH=user:pass scripts/staging_smoke.sh
# Checks the access gate, health through the proxy, key pages in two languages, search, a detail page,
# and that a client-supplied X-Forwarded-For header cannot choose its own rate-limit key.
set -euo pipefail
URL="${STAGING_URL:?set STAGING_URL}"
AUTH="${STAGING_BASIC_AUTH:?set STAGING_BASIC_AUTH}"
fail=0

check() { # name expected actual
  if [ "$2" = "$3" ]; then echo "ok   $1 ($3)"; else echo "FAIL $1: expected $2, got $3"; fail=1; fi
}
code() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

check "page without credentials" 401 "$(code "$URL/en")"
check "API without credentials" 401 "$(code "$URL/api/v1/capabilities")"
check "wrong credentials" 401 "$(code -u "preview:not-the-password" "$URL/en")"
check "readiness through proxy" 200 "$(code -u "$AUTH" "$URL/api/health/ready")"
for page in /en /es /en/resources "/en/resources?category=legal&area=Aurora" /en/get-help /en/plan /ar; do
  check "page $page" 200 "$(code -u "$AUTH" "$URL$page")"
done

caps="$(curl -s -u "$AUTH" "$URL/api/v1/capabilities")"
case "$caps" in *'"mode":"demo"'*) echo "ok   demo mode reported";; *) echo "FAIL capabilities: $caps"; fail=1;; esac
curl -s -u "$AUTH" "$URL/en" | grep -q "Demo mode" && echo "ok   demo banner shown" || { echo "FAIL demo banner missing"; fail=1; }

slug="$(curl -s -u "$AUTH" -X POST -H 'content-type: application/json' -d '{"categories":["legal"]}' \
  "$URL/api/v1/resources/search" | python3 -c 'import json,sys; print(json.load(sys.stdin)["items"][0]["slug"])')"
check "detail page $slug" 200 "$(code -u "$AUTH" "$URL/en/resources/$slug")"

# Spoofed forwarding headers must not reset the per-client search limit. Limits use fixed
# one-minute windows, so the loop can straddle a boundary: 2 x limit + 5 attempts guarantees
# one window goes over whatever the start time (default limit 60 per minute).
limited=0
for i in $(seq 1 "${SMOKE_SEARCH_ATTEMPTS:-125}"); do
  status="$(code -u "$AUTH" -H "X-Forwarded-For: 198.51.100.$i" -X POST -H 'content-type: application/json' \
    -d '{}' "$URL/api/v1/resources/search")"
  if [ "$status" = 429 ]; then limited=1; break; fi
done
check "spoofed X-Forwarded-For still rate limited" 1 "$limited"

exit "$fail"
