#!/usr/bin/env bash
# Restore a gzip-compressed pg_dump produced by scripts/backup.sh.
set -euo pipefail

FILE="${1:?usage: $0 <backup.sql.gz> [compose|kubernetes pod]}"
MODE="${2:-compose}"

test -f "$FILE" || { echo "no such backup: $FILE" >&2; exit 1; }

case "$MODE" in
  compose)
    gunzip -c "$FILE" | docker compose exec -T db psql -U linkpulse -d linkpulse
    ;;
  kubernetes)
    POD="${3:-linkpulse-db-0}"
    gunzip -c "$FILE" | kubectl -n linkpulse exec -i "$POD" -- psql -U linkpulse -d linkpulse
    ;;
  *)
    echo "usage: $0 <backup.sql.gz> {compose|kubernetes [pod]}" >&2
    exit 2
    ;;
esac

echo "restore complete; run scripts/smoke.sh to verify"
