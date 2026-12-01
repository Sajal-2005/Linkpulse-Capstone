#!/usr/bin/env bash
# Backup the LinkPulse database from either Compose or Kubernetes.
#   scripts/backup.sh compose
#   scripts/backup.sh kubernetes linkpulse-db-0
set -euo pipefail

MODE="${1:-compose}"
mkdir -p backups
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="backups/linkpulse-${STAMP}.sql.gz"

case "$MODE" in
  compose)
    docker compose exec -T db pg_dump -U linkpulse -d linkpulse --clean --if-exists \
      | gzip > "$OUT"
    ;;
  kubernetes)
    POD="${2:-linkpulse-db-0}"
    kubectl -n linkpulse exec "$POD" -- pg_dump -U linkpulse -d linkpulse --clean --if-exists \
      | gzip > "$OUT"
    ;;
  *)
    echo "usage: $0 {compose|kubernetes [pod]}" >&2
    exit 2
    ;;
esac

echo "backup written to ${OUT} ($(du -h "$OUT" | cut -f1))"
