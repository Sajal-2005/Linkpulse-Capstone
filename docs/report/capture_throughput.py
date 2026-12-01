#!/usr/bin/env python3
"""Sample /metrics while a small load generator runs, for the report chart."""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8090"
DURATION = 22
CONCURRENCY = 4
SLUGS = ["launch-notes", "platform-docs", "demo-video", "status-page"]
stop = threading.Event()
sent = [0] * CONCURRENCY


def load(worker: int) -> None:
    index = worker
    while not stop.is_set():
        slug = SLUGS[index % len(SLUGS)]
        sent[worker] += 1
        try:
            # Redirects are expected; do not follow them off-host.
            urllib.request.urlopen(f"{BASE}/s/{slug}", timeout=5).read()
        except Exception:
            pass
        index += 1
        time.sleep(0.02)


def total_requests() -> float:
    text = urllib.request.urlopen(f"{BASE}/metrics", timeout=5).read().decode()
    total = 0.0
    for line in text.splitlines():
        if line.startswith("linkpulse_http_requests_total{"):
            if 'endpoint="metrics.scrape"' in line:
                continue
            total += float(line.rsplit(" ", 1)[1])
    return total


def main() -> None:
    workers = [threading.Thread(target=load, args=(i,), daemon=True) for i in range(CONCURRENCY)]
    for worker in workers:
        worker.start()

    samples = []
    previous_total = total_requests()
    previous_time = time.time()
    started = previous_time
    while time.time() - started < DURATION:
        time.sleep(0.5)
        now = time.time()
        current = total_requests()
        samples.append(
            {
                "t": round(now - previous_time, 2),
                "rps": round((current - previous_total) / max(now - previous_time, 0.001), 1),
            }
        )
        previous_total, previous_time = current, now

    stop.set()
    for worker in workers:
        worker.join(timeout=2)

    path = Path(__file__).resolve().parents[2] / "reports" / "throughput.json"
    path.write_text(json.dumps({"samples": samples, "sent": sum(sent)}, indent=2))
    rates = [sample["rps"] for sample in samples]
    print(f"requests sent: {sum(sent)}  samples: {len(samples)}  "
          f"mean rps: {sum(rates) / len(rates):.1f}  peak: {max(rates):.1f}")


if __name__ == "__main__":
    main()
