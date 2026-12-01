#!/usr/bin/env bash
# Load deterministic demonstration data (idempotent thanks to ON CONFLICT).
set -euo pipefail
cd "$(dirname "$0")/.."

DATABASE_URL="${DATABASE_URL:-postgresql://linkpulse:linkpulse-local@127.0.0.1:5432/linkpulse}"

python3 - <<'PY'
import os
from pathlib import Path

import psycopg

dsn = os.environ["DATABASE_URL"]
sql = Path("seeds/demo.sql").read_text(encoding="utf-8")
with psycopg.connect(dsn) as conn:
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
print("demo data loaded")
PY
