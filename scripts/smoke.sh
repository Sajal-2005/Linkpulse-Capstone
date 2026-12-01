#!/usr/bin/env bash
# Verify the stack end to end. Exits non-zero on the first failed assertion.
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8090}"
SLUG="${SLUG:-smoke-$(date +%s)}"
failures=0

check() {
  local name="$1" expected="$2" actual="$3"
  if [[ "$actual" == "$expected" ]]; then
    printf '  ok    %-28s %s\n' "$name" "$actual"
  else
    printf '  FAIL  %-28s expected %s got %s\n' "$name" "$expected" "$actual"
    failures=$((failures + 1))
  fi
}

echo "LinkPulse smoke test against ${BASE_URL}"

code=$(curl -s -o /dev/null -w '%{http_code}' "${BASE_URL}/health/live")
check "liveness" 200 "$code"

code=$(curl -s -o /dev/null -w '%{http_code}' "${BASE_URL}/health/ready")
check "readiness" 200 "$code"

target="https://example.com/smoke/${SLUG}"
code=$(curl -s -o /tmp/linkpulse-create.json -w '%{http_code}' \
  -X POST "${BASE_URL}/api/links" \
  -H 'Content-Type: application/json' \
  -d "{\"target_url\":\"${target}\",\"slug\":\"${SLUG}\",\"title\":\"Smoke test\"}")
check "create link" 201 "$code"

code=$(curl -s -o /dev/null -w '%{http_code}' "${BASE_URL}/s/${SLUG}")
check "redirect" 302 "$code"

clicks=$(curl -s "${BASE_URL}/api/links/${SLUG}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["link"]["click_count"])')
check "click captured" 1 "$clicks"

code=$(curl -s -o /dev/null -w '%{http_code}' "${BASE_URL}/metrics")
check "metrics scrape" 200 "$code"

code=$(curl -s -o /dev/null -w '%{http_code}' -X DELETE "${BASE_URL}/api/links/${SLUG}")
check "delete link" 204 "$code"

if (( failures > 0 )); then
  echo "smoke test failed: ${failures} assertion(s)"
  exit 1
fi
echo "smoke test passed"
