#!/usr/bin/env bash
# Apply numbered SQL migrations against DATABASE_URL (defaults to Compose db).
set -euo pipefail
cd "$(dirname "$0")/.."

export DATABASE_URL="${DATABASE_URL:-postgresql://linkpulse:linkpulse-local@127.0.0.1:5432/linkpulse}"

python3 - <<'PY'
from app.config import Settings
from app.db import apply_migrations, open_connection

settings = Settings.from_env()
conn = open_connection(settings.database_url)
try:
    applied = apply_migrations(conn)
finally:
    conn.close()

print(f"applied {len(applied)} migration(s): {', '.join(applied) if applied else 'none'}")
PY
