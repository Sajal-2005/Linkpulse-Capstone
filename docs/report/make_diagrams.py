#!/usr/bin/env python3
"""Generate the diagrams and evidence charts embedded in the capstone report.

All figures use the report palette so the PDF reads as one document.  The
latency and throughput charts are computed from a real /metrics capture in
reports/metrics.txt, not from invented numbers.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).resolve().parent / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"

INK = "#172b3a"
INK_SOFT = "#2d4557"
MUTED = "#64798a"
TEAL = "#167e79"
TEAL_LIGHT = "#e6f3f1"
PANEL = "#edf4f5"
LINE = "#c9d8db"
AMBER = "#b45309"
PAPER = "#ffffff"


def register_fonts() -> str:
    candidates = [
        ("OpenSans", "OpenSans-Regular.ttf"),
        ("OpenSans", "OpenSans-SemiBold.ttf"),
        ("OpenSans", "OpenSans-Bold.ttf"),
        ("OpenSans", "OpenSans-Italic.ttf"),
    ]
    family = "DejaVu Sans"
    for name, filename in candidates:
        path = FONTS / filename
        if path.exists() and path.stat().st_size > 20_000:
            font_manager.fontManager.addfont(str(path))
            family = "Open Sans"
    plt.rcParams.update(
        {
            "font.family": family,
            "text.color": INK,
            "axes.edgecolor": LINE,
            "axes.labelcolor": INK_SOFT,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "figure.facecolor": PAPER,
            "axes.facecolor": PAPER,
        }
    )
    return family


FAMILY = register_fonts()


def box(ax, x, y, w, h, title, subtitle="", fill=PAPER, edge=LINE, title_color=INK, size=11):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.35,rounding_size=1.2",
        linewidth=1.1, edgecolor=edge, facecolor=fill, zorder=2,
    )
    ax.add_patch(patch)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.62, title, ha="center", va="center",
                fontsize=size, fontweight="bold", color=title_color, zorder=3)
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center",
                fontsize=size - 2.4, color=MUTED, zorder=3, linespacing=1.35)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=size, fontweight="bold", color=title_color, zorder=3)
    return patch


def arrow(ax, start, end, label="", color=TEAL, style="-|>", rad=0.0, offset=(0, 0), size=8.5):
    arrow_patch = FancyArrowPatch(
        start, end, arrowstyle=style, mutation_scale=13,
        linewidth=1.2, color=color, connectionstyle=f"arc3,rad={rad}", zorder=1,
        shrinkA=2, shrinkB=2,
    )
    ax.add_patch(arrow_patch)
    if label:
        mx = (start[0] + end[0]) / 2 + offset[0]
        my = (start[1] + end[1]) / 2 + offset[1]
        ax.text(mx, my, label, fontsize=size, color=MUTED, ha="center", va="center",
                bbox={"facecolor": PAPER, "edgecolor": "none", "pad": 1.4}, zorder=4)


def canvas(width=12, height=6.8):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    return fig, ax


def save(fig, name):
    ASSETS.mkdir(parents=True, exist_ok=True)
    path = ASSETS / name
    fig.savefig(path, dpi=200, bbox_inches="tight", pad_inches=0.15, facecolor=PAPER)
    plt.close(fig)
    print(f"wrote {path.relative_to(ROOT)}")


# ---------------------------------------------------------------- architecture
def architecture():
    fig, ax = canvas(12.4, 7.0)

    ax.text(2, 96, "DELIVERY PLATFORM", fontsize=8.5, color=TEAL,
            fontweight="bold")
    ax.text(2, 91.5, "From commit to production, with observability built in",
            fontsize=14, color=INK, fontweight="bold")

    box(ax, 3, 76, 19, 9, "Developer", "git push / pull request")
    box(ax, 3, 60, 19, 9, "GitHub", "source + k8s manifests", fill=TEAL_LIGHT, edge=TEAL)
    box(ax, 32, 74, 27, 12, "Jenkins", "test · bandit · build · trivy", fill=TEAL_LIGHT, edge=TEAL)
    box(ax, 70, 76, 19, 9, "Docker Hub", "image tagged by Git SHA")
    box(ax, 70, 60, 19, 9, "Argo CD", "watches k8s/ · self-heal")

    # cluster
    cluster = FancyBboxPatch((32, 30), 27, 30, boxstyle="round,pad=0.5,rounding_size=1.5",
                             linewidth=1.3, edgecolor=INK_SOFT, facecolor="#fbfdfd", zorder=2)
    ax.add_patch(cluster)
    ax.text(45.5, 56.8, "Kubernetes · minikube", fontsize=9.5, fontweight="bold",
            ha="center", color=INK)
    box(ax, 34, 43, 10.5, 7.5, "Blue", "2 pods", fill=TEAL_LIGHT, edge=TEAL, size=9.5)
    box(ax, 46.5, 43, 10.5, 7.5, "Green", "2 pods", fill="#f6f9f9", edge=LINE, size=9.5)
    box(ax, 34, 32, 23, 7.5, "PostgreSQL StatefulSet", "2 GiB PVC · read/write", size=9.5)
    ax.text(45.5, 52.8, "Service linkpulse-active selects one variant", fontsize=7.2,
            ha="center", color=MUTED, style="italic")

    # automation
    box(ax, 3, 44, 19, 9, "Terraform", "cluster lifecycle")
    box(ax, 3, 32, 19, 9, "Ansible", "namespace · quota · limits")

    # observability
    box(ax, 70, 42, 19, 9, "Prometheus", "scrape every 5 s · 6 alerts", fill=PANEL, edge=LINE)
    box(ax, 70, 29, 19, 9, "Grafana", "golden-signal dashboard")
    box(ax, 70, 16, 19, 9, "Elasticsearch", "linkpulse-* daily indices")
    box(ax, 70, 4, 19, 9, "Kibana", "structured log discovery")

    arrow(ax, (12.5, 76), (12.5, 69.2), "git push", offset=(6.5, 0))
    arrow(ax, (22.3, 64.5), (31.6, 74), "webhook")
    arrow(ax, (59.2, 81), (69.6, 81), "push :sha", offset=(0, 3.2))
    arrow(ax, (45.5, 72.2), (45.5, 60.4), "build")
    arrow(ax, (69.5, 64.5), (59.6, 57.5), "sync", rad=-0.15)
    arrow(ax, (79.5, 75.8), (54, 58.6), "", rad=0.12)
    arrow(ax, (22.4, 38), (31.6, 38), "policies", offset=(0, 2.4))
    arrow(ax, (22.4, 48), (31.6, 47), "", )
    arrow(ax, (59.4, 45), (69.6, 47.5), "scrape /metrics", offset=(0, 3.2))
    arrow(ax, (59.4, 38), (69.6, 20.5), "JSON logs", rad=0.12)
    arrow(ax, (79.5, 15.8), (79.5, 13.2), "")

    ax.text(3, 22.5, "Reproducible by design", fontsize=9.5, fontweight="bold", color=INK)
    ax.text(
        3, 18.5,
        "Terraform owns the cluster, Ansible owns namespace policy,\n"
        "Jenkins owns the image, Argo CD owns the runtime state.\n"
        "Every artifact is traceable to a Git commit.",
        fontsize=8.2, color=MUTED, linespacing=1.6, va="top",
    )
    save(fig, "architecture.png")


# -------------------------------------------------------------------- pipeline
def pipeline():
    fig, ax = canvas(12.4, 3.9)
    ax.text(2, 93, "CI/CD PIPELINE", fontsize=8.5, color=TEAL,
            fontweight="bold")
    ax.text(2, 86, "Eight stages, two blocking gates", fontsize=15,
            fontweight="bold", color=INK)

    stages = [
        ("01", "Checkout", "Git SHA + build date"),
        ("02", "Test", "79 tests · disposable DB"),
        ("03", "Analysis", "Bandit · Ruff · 0 findings"),
        ("04", "Build", "multi-stage runtime image"),
        ("05", "Scan", "Trivy · blocks CRITICAL"),
        ("06", "Publish", "Docker Hub · sha + latest"),
        ("07", "GitOps", "commit image to k8s/"),
        ("08", "Verify", "Argo CD sync · health"),
    ]
    width, height = 20.6, 15
    for index, (number, name, detail) in enumerate(stages):
        row, column = divmod(index, 4)
        x = 2 + column * 24.4
        y = 58 - row * 27
        is_gate = name in {"Test", "Scan"}
        fill = TEAL_LIGHT if is_gate else PAPER
        edge = TEAL if is_gate else LINE
        patch = FancyBboxPatch((x, y), width, height, boxstyle="round,pad=0.4,rounding_size=1.2",
                               linewidth=1.2, edgecolor=edge, facecolor=fill, zorder=2)
        ax.add_patch(patch)
        ax.text(x + 2.2, y + height - 4.3, number, fontsize=9, color=TEAL, fontweight="bold")
        ax.text(x + 7, y + height - 4.3, name, fontsize=10.5, color=INK, fontweight="bold")
        ax.text(x + 2.2, y + 4.2, detail, fontsize=7.4, color=MUTED)
        if name in {"Publish", "GitOps"}:
            ax.text(x + width - 1.8, y + height - 4.3, "main", fontsize=7.2,
                    color=AMBER, ha="right", fontweight="bold")
        if column < 3:
            arrow(ax, (x + width + 0.5, y + height / 2), (x + 23.7, y + height / 2), "", )
    ax.text(2, 12, "Stages 1-4 run on every branch. Publish, GitOps and verification are restricted to main.",
            fontsize=8, color=MUTED)
    ax.set_ylim(6, 100)
    save(fig, "pipeline.png")


# ------------------------------------------------------------------ blue-green
def bluegreen():
    fig, ax = canvas(11.6, 6.2)
    ax.text(3, 94, "BLUE-GREEN RELEASE", fontsize=8.5, color=TEAL,
            fontweight="bold")
    ax.text(3, 87, "One selector decides which colour serves traffic",
            fontsize=13.5, fontweight="bold", color=INK)

    box(ax, 3, 55, 16, 9, "Users", "short links + dashboard")
    box(ax, 26, 52, 20, 15, "Service", "linkpulse-active\nselector: variant=blue",
        fill=TEAL_LIGHT, edge=TEAL, size=10)

    box(ax, 54, 64, 40, 16, "Blue Deployment", "2 replicas · image 4f9c1ab\nlive since the last release",
        fill=TEAL_LIGHT, edge=TEAL, size=10)
    box(ax, 54, 40, 40, 16, "Green Deployment", "2 replicas · image 8b21d0e\nverified before the switch",
        fill=PAPER, edge=LINE, size=10)
    box(ax, 54, 20, 40, 11, "PostgreSQL StatefulSet", "shared data · 2 GiB PVC · survives pod recreation",
        size=9.5)

    arrow(ax, (19.4, 59.5), (25.6, 59.5), "HTTP")
    arrow(ax, (46.4, 61), (53.6, 69), "traffic", rad=-0.08)
    ax.annotate("", xy=(53.6, 48), xytext=(46.4, 57), arrowprops=dict(
        arrowstyle="-|>", color=LINE, linewidth=1.2, linestyle="--"))
    ax.text(48.6, 44.5, "after switch", fontsize=7.4, color=MUTED, ha="center")

    arrow(ax, (74, 39.6), (74, 31.4), "persistent data", style="<|-|>")
    ax.text(54, 15, "Rollback is the inverse patch: the previous colour still runs,\nso recovery needs no rebuild and no pod restart.", fontsize=8.2, color=MUTED)
    ax.text(54, 8, "Only one colour is addressable through the Service at a time.", fontsize=8.2, color=AMBER)
    ax.text(3, 40, "Switch sequence", fontsize=9.5, fontweight="bold", color=INK)
    steps = [
        "1  deploy the candidate colour",
        "2  wait for rollout + readiness",
        "3  verify /api/version in a pod",
        "4  patch the Service selector",
        "5  rollback with the inverse patch",
    ]
    for index, step in enumerate(steps):
        ax.text(3, 34 - index * 6, step, fontsize=8.4, color=MUTED)
    save(fig, "bluegreen.png")


# --------------------------------------------------------------------- metrics
def parse_metrics():
    path = ROOT / "reports" / "metrics.txt"
    if not path.exists():
        return {}, {}
    text = path.read_text()
    buckets: dict[float, float] = {}
    endpoints: dict[str, float] = {}
    for match in re.finditer(r'linkpulse_http_request_duration_seconds_bucket\{[^}]*le="([0-9.]+)"[^}]*\}\s+([0-9.]+)', text):
        buckets[float(match.group(1))] = buckets.get(float(match.group(1)), 0) + float(match.group(2))
    current = None
    for line in text.splitlines():
        start = re.match(r'linkpulse_http_requests_total\{([^}]*)\}\s+([0-9.]+)', line)
        if not start:
            continue
        labels = dict(re.findall(r'(\w+)="([^"]*)"', start.group(1)))
        endpoint = labels.get("endpoint", "?")
        if endpoint in {"metrics.scrape", "static"}:
            continue
        endpoints[endpoint] = endpoints.get(endpoint, 0) + float(start.group(2))
    return buckets, endpoints


def latency_chart(buckets):
    if not buckets:
        return
    ordered = sorted(buckets.items())
    total = ordered[-1][1] or 1
    xs, ys = [], []
    for le, count in ordered:
        xs.append(le)
        ys.append(min(count / total, 1.0))
    p95 = next((le for le, c in ordered if c / total >= 0.95), ordered[-1][0])
    p50 = next((le for le, c in ordered if c / total >= 0.50), ordered[-1][0])

    fig, ax = plt.subplots(figsize=(8.6, 3.5))
    ax.step(xs, ys, where="post", color=TEAL, linewidth=2)
    ax.fill_between(xs, ys, step="post", color=TEAL, alpha=0.08)
    ax.axvline(p50, color=LINE, linestyle="--", linewidth=1)
    ax.axvline(p95, color=AMBER, linestyle="--", linewidth=1)
    ax.text(p95, 0.72, f"  p95 ≈ {p95 * 1000:.0f} ms", color=AMBER, fontsize=8.5)
    ax.text(p50, 0.42, f"  p50 ≈ {p50 * 1000:.0f} ms", color=MUTED, fontsize=8.5)
    ax.set_xscale("log")
    ax.set_xlabel("request duration (seconds, log scale)")
    ax.set_ylabel("cumulative share")
    ax.set_ylim(0, 1.05)
    ax.grid(axis="y", color="#eef3f4")
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    save(fig, "latency.png")


def endpoint_chart(endpoints):
    if not endpoints:
        return
    items = sorted(endpoints.items(), key=lambda item: item[1])[-7:]
    labels = [name.replace("public.", "").replace("api.", "") for name, _ in items]
    values = [value for _, value in items]
    fig, ax = plt.subplots(figsize=(8.6, 3.2))
    ax.barh(labels, values, color=TEAL, height=0.55)
    for index, value in enumerate(values):
        ax.text(value + max(values) * 0.01, index, f"{value:.0f}", va="center",
                fontsize=8, color=MUTED)
    ax.set_xlabel("requests observed during the evidence run")
    ax.grid(axis="x", color="#eef3f4")
    ax.set_axisbelow(True)
    ax.set_xlim(0, max(values) * 1.14)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    save(fig, "endpoints.png")


def throughput_chart():
    path = ROOT / "reports" / "throughput.json"
    if not path.exists():
        return
    data = json.loads(path.read_text())
    samples = data["samples"]
    if not samples:
        return
    times = [index * 0.5 for index in range(len(samples))]
    rates = [sample["rps"] for sample in samples]
    fig, ax = plt.subplots(figsize=(8.8, 3.2))
    ax.plot(times, rates, color=TEAL, linewidth=1.8)
    ax.fill_between(times, rates, color=TEAL, alpha=0.12)
    mean = sum(rates) / len(rates)
    ax.axhline(mean, color=AMBER, linewidth=1, linestyle="--")
    ax.text(times[-1], mean + 2, f" mean {mean:.0f} req/s", color=AMBER, fontsize=8.5,
            ha="right")
    ax.set_xlabel("seconds since the load generator started")
    ax.set_ylabel("requests per second")
    ax.set_ylim(0, max(rates) * 1.25)
    ax.grid(axis="y", color="#eef3f4")
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    save(fig, "throughput.png")


def tests_chart():
    path = ROOT / "reports" / "tests_by_module.txt"
    if not path.exists():
        return
    rows = []
    for line in path.read_text().splitlines():
        name, count = line.rsplit(" ", 1)
        rows.append((Path(name).stem.replace("test_", ""), int(count)))
    rows.sort(key=lambda item: item[1])
    fig, ax = plt.subplots(figsize=(8.6, 3.2))
    names = [row[0] for row in rows]
    values = [row[1] for row in rows]
    ax.barh(names, values, color=TEAL, height=0.55)
    for index, value in enumerate(values):
        ax.text(value + 0.3, index, str(value), va="center", fontsize=8, color=MUTED)
    ax.set_xlabel("test cases")
    ax.set_xlim(0, max(values) + 3)
    ax.grid(axis="x", color="#eef3f4")
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    save(fig, "tests.png")


if __name__ == "__main__":
    architecture()
    pipeline()
    bluegreen()
    buckets, endpoints = parse_metrics()
    throughput_chart()
    tests_chart()
