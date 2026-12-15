#!/usr/bin/env bash
# Smoke test for a running deployment: a private preview or the public site.
#   STAGING_URL=http://localhost:3000 STAGING_BASIC_AUTH=user:pass scripts/staging_smoke.sh     # private demo
#   STAGING_URL=https://<site> EXPECT_MODE=production scripts/staging_smoke.sh                 # public site
# Checks the access gate (when one is set), health through the proxy, key pages in several languages,
# search and a detail page, security headers, robots.txt, and that a client-supplied X-Forwarded-For
# header cannot choose its own rate-limit key.
set -euo pipefail
URL="${STAGING_URL:?set STAGING_URL}"
AUTH="${STAGING_BASIC_AUTH:-}"
MODE="${EXPECT_MODE:-demo}"
fail=0

check() { # name expected actual
  if [ "$2" = "$3" ]; then echo "ok   $1 ($3)"; else echo "FAIL $1: expected $2, got $3"; fail=1; fi
}
auth=()
[ -n "$AUTH" ] && auth=(-u "$AUTH")
code() { curl -s -o /dev/null -w '%{http_code}' "${auth[@]}" "$@"; }

if [ -n "$AUTH" ]; then
  check "page without credentials" 401 "$(curl -s -o /dev/null -w '%{http_code}' "$URL/en")"
  check "API without credentials" 401 "$(curl -s -o /dev/null -w '%{http_code}' "$URL/api/v1/capabilities")"
  check "wrong credentials" 401 "$(curl -s -o /dev/null -w '%{http_code}' -u "preview:not-the-password" "$URL/en")"
fi
check "readiness through proxy" 200 "$(code "$URL/api/health/ready")"
for page in /en /es /en/resources "/en/resources?category=legal&area=Aurora" /en/get-help /en/plan /en/ask /ar \
  /en/about /en/privacy /en/terms /robots.txt; do
  check "page $page" 200 "$(code "$URL$page")"
done

caps="$(curl -s "${auth[@]}" "$URL/api/v1/capabilities")"
case "$caps" in *"\"mode\":\"$MODE\""*) echo "ok   $MODE mode reported";; *) echo "FAIL capabilities: $caps"; fail=1;; esac
home="$(curl -s "${auth[@]}" "$URL/en")"
if [ "$MODE" = demo ]; then
  grep -q "Demo mode" <<<"$home" && echo "ok   demo banner shown" || { echo "FAIL demo banner missing"; fail=1; }
else
  grep -q "Demo mode" <<<"$home" && { echo "FAIL demo banner shown in $MODE mode"; fail=1; } || echo "ok   no demo banner"
  grep -q "OpenAid is a personal project" <<<"$home" && echo "ok   project notice shown" || { echo "FAIL project notice missing"; fail=1; }
fi

headers="$(curl -s -D - -o /dev/null "${auth[@]}" "$URL/en" | tr -d '\r')"
for h in content-security-policy strict-transport-security x-content-type-options x-frame-options; do
  grep -qi "^$h:" <<<"$headers" && echo "ok   header $h" || { echo "FAIL header $h missing"; fail=1; }
done
robots="$(curl -s "${auth[@]}" "$URL/robots.txt")"
if [ -n "$AUTH" ]; then
  grep -q "Disallow: /$" <<<"$robots" && echo "ok   private preview not indexed" || { echo "FAIL robots.txt allows indexing"; fail=1; }
fi

slug="$(curl -s "${auth[@]}" -X POST -H 'content-type: application/json' -d '{"categories":["legal"]}' \
  "$URL/api/v1/resources/search" | python3 -c 'import json,sys; print(json.load(sys.stdin)["items"][0]["slug"])')"
check "detail page $slug" 200 "$(code "$URL/en/resources/$slug")"

# Spoofed forwarding headers must not reset the per-client search limit. Limits use fixed
# one-minute windows, so the loop can straddle a boundary: 2 x limit + 5 attempts guarantees
# one window goes over whatever the start time (default limit 60 per minute).
limited=0
for i in $(seq 1 "${SMOKE_SEARCH_ATTEMPTS:-125}"); do
  status="$(code -H "X-Forwarded-For: 198.51.100.$i" -X POST -H 'content-type: application/json' \
    -d '{}' "$URL/api/v1/resources/search")"
  if [ "$status" = 429 ]; then limited=1; break; fi
done
check "spoofed X-Forwarded-For still rate limited" 1 "$limited"

exit "$fail"
