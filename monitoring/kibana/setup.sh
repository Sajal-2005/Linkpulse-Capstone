#!/usr/bin/env bash
# Create the Kibana data view and a saved search for the LinkPulse log index.
set -euo pipefail

KIBANA_URL="${KIBANA_URL:-http://127.0.0.1:5601}"
INDEX_PATTERN="${INDEX_PATTERN:-linkpulse-*}"

echo "Waiting for Kibana at ${KIBANA_URL} ..."
for _ in $(seq 1 60); do
  if curl -fsS "${KIBANA_URL}/api/status" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "Creating data view ${INDEX_PATTERN}"
curl -fsS -X POST "${KIBANA_URL}/api/data_views/data_view" \
  -H 'Content-Type: application/json' \
  -k \
  -d "{\"data_view\":{\"title\":\"${INDEX_PATTERN}\",\"name\":\"LinkPulse logs\",\"timeFieldName\":\"@timestamp\"}}" \
  | sed 's/,"/\n"/g' | head -20

echo
echo "Open ${KIBANA_URL}/app/discovery to inspect events."
