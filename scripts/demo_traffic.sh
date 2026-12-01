#!/usr/bin/env bash
# Generate reproducible redirect traffic for the observability demonstration.
#   scripts/demo_traffic.sh [requests] [base-url]
set -euo pipefail

REQUESTS="${1:-300}"
BASE_URL="${2:-http://127.0.0.1:8090}"
SLUGS=("launch-notes" "platform-docs" "demo-video" "status-page")
AGENTS=(
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/131.0 Safari/537.36"
  "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) Mobile/15E148"
  "Mozilla/5.0 (iPad; CPU OS 18_1 like Mac OS X) Tablet/15E148"
  "Mozilla/5.0 (X11; Linux x86_64) Firefox/133.0"
)
REFERRERS=("https://news.ycombinator.com/" "https://example.com/blog" "" "https://mail.google.com/")

echo "Sending ${REQUESTS} redirects to ${BASE_URL}"
for i in $(seq 1 "$REQUESTS"); do
  slug="${SLUGS[$((i % ${#SLUGS[@]}))]}"
  agent="${AGENTS[$((i % ${#AGENTS[@]}))]}"
  referrer="${REFERRERS[$((i % ${#REFERRERS[@]}))]}"
  curl -s -o /dev/null -A "$agent" -e "$referrer" "${BASE_URL}/s/${slug}" &
  if (( i % 25 == 0 )); then
    wait
    printf '.'
  fi
done
wait
echo
echo "done"
