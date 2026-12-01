#!/usr/bin/env bash
# Copy the last N application log lines into ./logs/app.log, where Logstash
# picks them up (mounted at /var/log/linkpulse). Works for Compose and for the
# Kubernetes Deployment when a pod name is supplied.
#   scripts/ship_logs.sh            # compose
#   scripts/ship_logs.sh <pod-name> # kubernetes
set -euo pipefail
cd "$(dirname "$0")/.."

LINES="${LINES:-500}"
mkdir -p logs
OUT="logs/app.log"
POD="${1:-}"

if [[ -n "$POD" ]]; then
  kubectl -n "${NAMESPACE:-linkpulse}" logs "$POD" --tail="$LINES" \
    | grep '^{' >> "$OUT"
else
  docker compose logs --no-color --tail="$LINES" app \
    | grep '^{' >> "$OUT" || true
fi

total=$(wc -l < "$OUT" | tr -d ' ')
echo "shipped ${total} JSON lines to ${OUT}"
