#!/bin/bash
# Smoke-test a *running* stack (scripts/start.sh) end to end over HTTP.
# Read-only: does not upload anything or change data files.
API="${API:-http://localhost:8000}"
WEB="${WEB:-http://localhost:3000}"
fail=0

check() {  # check <url> <expected-status> [jq-ish grep pattern]
  code=$(curl -s -o /tmp/oc_smoke.$$ -w '%{http_code}' "$1")
  if [ "$code" = "$2" ] && { [ -z "$3" ] || grep -q "$3" /tmp/oc_smoke.$$; }; then
    printf "  ✔ %-55s %s\n" "$1" "$code"
  else
    printf "  ✗ %-55s %s (expected %s %s)\n" "$1" "$code" "$2" "$3"; fail=1
  fi
}

echo "API ($API)"
check "$API/api/health" 200 '"status":"ok"'
check "$API/api/summary" 200 '"kpis"'
check "$API/api/dumps/active" 200 'FeatureCollection'
check "$API/api/priority" 200 '"tier":"P1"'
check "$API/api/scenario/optimize?budget_inr=150000" 200 '"plan"'
check "$API/api/hotspots/emerging" 200 '"hotspots"'
check "$API/api/briefing" 200 '"headline"'
check "$API/api/routes/static" 200
check "$API/api/forecast" 200 '"forecast"'
check "$API/api/anomalies" 200 '"alerts"'
check "$API/api/wards" 200 '"worst"'
check "$API/api/compliance/26" 200 '"swm_compliance"'
check "$API/api/dumps/NOPE" 404 '"error"'

echo "Web ($WEB)"
check "$WEB/" 200 'OrbitClean'
check "$WEB/report" 200
check "$WEB/qr" 200
check "$WEB/mobile" 200
check "$WEB/api/proxy/api/health" 200 '"status"'

rm -f /tmp/oc_smoke.$$
[ $fail = 0 ] && echo "✔ Smoke test passed" || { echo "✗ Smoke test FAILED"; exit 1; }
