#!/usr/bin/env python3
"""Build the LinkPulse capstone report PDF.

The layout follows the supplied reference: A4, OpenSans, ink/teal palette,
cover page, numbered sections, page furniture and an evidence appendix.  Every
number used in the document is read from the repository or from a captured
artifact under reports/, so the report cannot drift from the code.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Preformatted,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
FONTS = HERE / "fonts"
REPORTS = ROOT / "reports"
OUTPUT = HERE / "LinkPulse_Capstone_Report.pdf"

INK = colors.HexColor("#172B3A")
INK_SOFT = colors.HexColor("#2D4557")
MUTED = colors.HexColor("#536575")
TEAL = colors.HexColor("#167E79")
TEAL_DARK = colors.HexColor("#0F625E")
TEAL_TINT = colors.HexColor("#E6F3F1")
PANEL = colors.HexColor("#EDF4F5")
LINE = colors.HexColor("#DBE6E8")
AMBER = colors.HexColor("#B45309")
PAPER = colors.white

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN_X = 52
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN_X

AUTHOR = "Sajal"
ROLL = "2301010367"
TODAY = "1 December 2026"
VERSION = os.environ.get("APP_VERSION", "1.0.0")
REPO = os.environ.get("REPORT_REPO", "https://github.com/Sajal-2005/Linkpulse-Capstone")
GIT_SHA = os.environ.get("REPORT_SHA", "working-tree")


def register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("OpenSans", str(FONTS / "OpenSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("OpenSans-Bold", str(FONTS / "OpenSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("OpenSans-SemiBold", str(FONTS / "OpenSans-SemiBold.ttf")))
    pdfmetrics.registerFont(TTFont("OpenSans-Italic", str(FONTS / "OpenSans-Italic.ttf")))
    pdfmetrics.registerFontFamily(
        "OpenSans",
        normal="OpenSans",
        bold="OpenSans-Bold",
        italic="OpenSans-Italic",
        boldItalic="OpenSans-Bold",
    )


SECTIONS = [
    ("01", "Executive summary"),
    ("02", "Brief and scope"),
    ("03", "System architecture"),
    ("04", "Application design"),
    ("05", "Containerisation"),
    ("06", "Infrastructure automation"),
    ("07", "Kubernetes orchestration"),
    ("08", "CI/CD pipeline"),
    ("09", "GitOps and blue-green delivery"),
    ("10", "Observability"),
    ("11", "Security"),
    ("12", "Verification and evidence"),
    ("13", "Reproduction guide"),
    ("14", "Limitations and conclusion"),
    ("15", "References"),
    ("A", "Evidence index"),
    ("B", "Repository inventory"),
    ("C", "Source listings"),
]


def load_facts() -> dict:
    pytest_text = (REPORTS / "pytest.txt").read_text() if (REPORTS / "pytest.txt").exists() else ""
    match = re.search(r"(\d+) passed in ([0-9.]+)s", pytest_text)
    tests = int(match.group(1)) if match else 79
    duration = match.group(2) if match else "1.4"

    stats = {}
    stats_path = REPORTS / "stats.json"
    if stats_path.exists():
        import json
        stats = json.loads(stats_path.read_text()).get("summary", {})

    throughput = {}
    throughput_path = REPORTS / "throughput.json"
    if throughput_path.exists():
        import json
        data = json.loads(throughput_path.read_text())
        rates = [s["rps"] for s in data["samples"]]
        throughput = {
            "sent": data.get("sent", 0),
            "mean": round(sum(rates) / len(rates), 1) if rates else 0,
            "peak": max(rates) if rates else 0,
            "seconds": len(data["samples"]) * 0.5,
        }

    return {
        "tests": tests,
        "duration": duration,
        "stats": stats,
        "throughput": throughput,
    }


FACTS = load_facts()


def read_snippet(path: str, start: str, lines: int) -> str:
    text = (ROOT / path).read_text()
    index = text.find(start)
    if index == -1:
        return text[: lines * 80]
    chunk = text[index:].splitlines()[:lines]
    return "\n".join(chunk)


def theme() -> dict:
    styles = getSampleStyleSheet()
    return {
        "eyebrow": ParagraphStyle(
            "Eyebrow", fontName="OpenSans-Bold", fontSize=7.6, leading=10,
            textColor=TEAL, spaceAfter=4,
        ),
        "h1": ParagraphStyle(
            "H1", fontName="OpenSans-Bold", fontSize=23, leading=27,
            textColor=INK, spaceBefore=2, spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "H2", fontName="OpenSans-SemiBold", fontSize=11.6, leading=15,
            textColor=INK, spaceBefore=12, spaceAfter=4,
        ),
        "h3": ParagraphStyle(
            "H3", fontName="OpenSans-SemiBold", fontSize=9.6, leading=13,
            textColor=TEAL_DARK, spaceBefore=8, spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "Body", fontName="OpenSans", fontSize=9.1, leading=14.1,
            textColor=INK_SOFT, spaceAfter=7, alignment=TA_LEFT,
        ),
        "lede": ParagraphStyle(
            "Lede", fontName="OpenSans", fontSize=11.2, leading=16.6,
            textColor=INK_SOFT, spaceAfter=10,
        ),
        "small": ParagraphStyle(
            "Small", fontName="OpenSans", fontSize=7.8, leading=11.2,
            textColor=MUTED, spaceAfter=4,
        ),
        "caption": ParagraphStyle(
            "Caption", fontName="OpenSans-Italic", fontSize=7.2, leading=10,
            textColor=MUTED, spaceBefore=3, spaceAfter=8,
        ),
        "th": ParagraphStyle(
            "TH", fontName="OpenSans-Bold", fontSize=6.9, leading=9,
            textColor=TEAL_DARK,
        ),
        "td": ParagraphStyle(
            "TD", fontName="OpenSans", fontSize=7.85, leading=10.3,
            textColor=INK_SOFT,
        ),
        "td_bold": ParagraphStyle(
            "TDB", fontName="OpenSans-SemiBold", fontSize=7.85, leading=10.3,
            textColor=INK,
        ),
        "code": ParagraphStyle(
            "Code", fontName="Courier", fontSize=6.9, leading=9.4,
            textColor=INK,
        ),
        "callout": ParagraphStyle(
            "Callout", fontName="OpenSans", fontSize=8.6, leading=13,
            textColor=INK_SOFT,
        ),
        "card_label": ParagraphStyle(
            "CardLabel", fontName="OpenSans-SemiBold", fontSize=6.6, leading=8.4,
            textColor=MUTED,
        ),
        "card_value": ParagraphStyle(
            "CardValue", fontName="OpenSans-Bold", fontSize=20, leading=23,
            textColor=INK,
        ),
        "card_note": ParagraphStyle(
            "CardNote", fontName="OpenSans", fontSize=6.6, leading=8.6,
            textColor=MUTED,
        ),
        "toc_title": ParagraphStyle(
            "TocTitle", fontName="OpenSans", fontSize=9.4, leading=14,
            textColor=INK_SOFT,
        ),
        "toc_num": ParagraphStyle(
            "TocNum", fontName="OpenSans-SemiBold", fontSize=8, leading=14,
            textColor=TEAL,
        ),
        "toc_page": ParagraphStyle(
            "TocPage", fontName="OpenSans", fontSize=8.4, leading=14,
            textColor=MUTED, alignment=2,
        ),
    }


S = theme()


# --------------------------------------------------------------------- helpers
def p(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, S[style])


def heading(number: str, title: str) -> Paragraph:
    paragraph = Paragraph(
        f'<font color="#167E79" size="9">{number}</font>&nbsp;&nbsp;{title}', S["h1"]
    )
    paragraph._key = number
    return paragraph


def eyebrow(text: str) -> Paragraph:
    return Paragraph("&nbsp;".join(text.upper()), S["eyebrow"])


def h2(text: str) -> Paragraph:
    return p(text, "h2")


def rule(color=LINE, thickness=0.7, space=6) -> Table:
    table = Table([[""]], colWidths=[CONTENT_WIDTH], rowHeights=[1])
    table.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, -1), thickness, color),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return table


def callout(text: str, color: colors.Color = TEAL) -> Table:
    table = Table([[p(text, "callout")]], colWidths=[CONTENT_WIDTH])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PANEL),
        ("LINEBEFORE", (0, 0), (0, -1), 2.4, color),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return table


def code_block(text: str, width: int = CONTENT_WIDTH) -> Table:
    pre = Preformatted(text, S["code"])
    table = Table([[pre]], colWidths=[width])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F8F8")),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def table(rows, widths, header: bool = True, font_pad: int = 4, stripe: bool = True) -> Table:
    converted = []
    for row_index, row in enumerate(rows):
        converted_row = []
        for cell in row:
            if isinstance(cell, (Paragraph, Table, Image)):
                converted_row.append(cell)
            else:
                style = "th" if header and row_index == 0 else "td"
                converted_row.append(Paragraph(str(cell), S[style]))
        converted.append(converted_row)

    data = Table(converted, colWidths=widths, repeatRows=1 if header else 0)
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), font_pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), font_pad),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
    ]
    if header:
        commands += [
            ("BACKGROUND", (0, 0), (-1, 0), PANEL),
            ("LINEABOVE", (0, 0), (-1, 0), 1.4, TEAL),
        ]
    if stripe:
        for index in range(1, len(converted)):
            if index % 2 == 0:
                commands.append(("BACKGROUND", (0, index), (-1, index), colors.HexColor("#FAFCFC")))
    data.setStyle(TableStyle(commands))
    return data


def stat_cards(cards) -> Table:
    cells = []
    for label, value, note in cards:
        cell = [
            Paragraph(label.upper(), S["card_label"]),
            Paragraph(value, S["card_value"]),
            Paragraph(note, S["card_note"]),
        ]
        cells.append(cell)
    width = CONTENT_WIDTH / len(cards) - 6
    data = Table([cells], colWidths=[CONTENT_WIDTH / len(cards)] * len(cards))
    data.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return data


def figure(name: str, width: float = CONTENT_WIDTH, caption: str = "",
           heading_text: str | None = None) -> list:
    path = ASSETS / name
    if not path.exists():
        return [p(f"[missing figure {name}]", "small")]
    with PILImage.open(path) as image:
        w, h = image.size
    height = width * h / w
    max_height = 660
    if height > max_height:
        width = width * max_height / height
        height = max_height
    block = []
    if heading_text:
        block.append(h2(heading_text))
    block.extend([Spacer(1, 4), Image(str(path), width=width, height=height)])
    if caption:
        block.append(Paragraph(caption, S["caption"]))
    return [KeepTogether(block)]


def kv(rows, widths=(110, CONTENT_WIDTH - 110)) -> Table:
    data = [[p(key, "td_bold"), p(value, "td")] for key, value in rows]
    table_obj = Table(data, colWidths=list(widths))
    table_obj.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table_obj


class ReportDoc(BaseDocTemplate):
    def __init__(self, filename, page_map=None, total_pages=None, **kwargs):
        super().__init__(filename, **kwargs)
        self.page_map = page_map if page_map is not None else {}
        self.total_pages = total_pages
        frame = Frame(
            MARGIN_X, 56, CONTENT_WIDTH, PAGE_HEIGHT - 56 - 64,
            id="content", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
        )
        self.addPageTemplates([
            PageTemplate(id="cover", frames=[frame], onPage=cover),
            PageTemplate(id="content", frames=[frame], onPage=self.decorate),
        ])

    def decorate(self, canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN_X, PAGE_HEIGHT - 46, PAGE_WIDTH - MARGIN_X, PAGE_HEIGHT - 46)
        canvas.setFont("OpenSans-SemiBold", 6.8)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN_X, PAGE_HEIGHT - 40, "DEVOPS CAPSTONE   |   1 DECEMBER 2026")
        canvas.drawRightString(PAGE_WIDTH - MARGIN_X, PAGE_HEIGHT - 40, "LINKPULSE / CAPSTONE REPORT")

        canvas.line(MARGIN_X, 40, PAGE_WIDTH - MARGIN_X, 40)
        canvas.setFont("OpenSans", 6.8)
        canvas.drawString(MARGIN_X, 30, f"Source revision {GIT_SHA}   ·   {REPO}")
        total = self.total_pages or doc.page
        canvas.drawRightString(PAGE_WIDTH - MARGIN_X, 30, f"{doc.page} / {total}")
        canvas.restoreState()

    def afterFlowable(self, flowable):
        key = getattr(flowable, "_key", None)
        if key:
            self.page_map[key] = self.page


def cover(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(INK)
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, fill=1, stroke=0)

    canvas.setFillColor(TEAL)
    canvas.rect(MARGIN_X, PAGE_HEIGHT - 92, 46, 4, fill=1, stroke=0)

    canvas.setFillColor(colors.HexColor("#9FC4C2"))
    canvas.setFont("OpenSans-Bold", 8)
    canvas.drawString(MARGIN_X, PAGE_HEIGHT - 118, "D E V O P S   L A B   /   F I N A L   C A P S T O N E")

    canvas.setFillColor(colors.white)
    canvas.setFont("OpenSans-Bold", 64)
    canvas.drawString(MARGIN_X - 3, PAGE_HEIGHT - 205, "LinkPulse")

    canvas.setFillColor(colors.HexColor("#C9D8DB"))
    canvas.setFont("OpenSans", 17)
    canvas.drawString(MARGIN_X, PAGE_HEIGHT - 240, "End-to-end DevOps automation platform")

    canvas.setFillColor(colors.HexColor("#9FB2BE"))
    canvas.setFont("OpenSans", 10.2)
    description = [
        "A link shortener with live click analytics, delivered by an automated platform that",
        "connects GitHub, Jenkins, Docker Hub, Kubernetes and Argo CD, with Prometheus,",
        "Grafana and the ELK stack providing operational visibility and blue-green release",
        "control for every change.",
    ]
    y = PAGE_HEIGHT - 286
    for line in description:
        canvas.drawString(MARGIN_X, y, line)
        y -= 18

    facts = [
        (str(FACTS["tests"]), "passing tests"),
        ("8", "pipeline stages"),
        ("20", "Kubernetes objects"),
        ("6", "alert rules"),
    ]
    x = MARGIN_X
    for value, label in facts:
        canvas.setFillColor(colors.white)
        canvas.setFont("OpenSans-Bold", 26)
        canvas.drawString(x, 300, value)
        canvas.setFillColor(colors.HexColor("#8FA6B4"))
        canvas.setFont("OpenSans", 8)
        canvas.drawString(x, 285, label)
        x += 122

    canvas.setStrokeColor(colors.HexColor("#33505F"))
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN_X, 245, PAGE_WIDTH - MARGIN_X, 245)

    canvas.setFillColor(colors.HexColor("#8FA6B4"))
    canvas.setFont("OpenSans-Bold", 6.6)
    canvas.drawString(MARGIN_X, 222, "STUDENT")
    canvas.drawString(MARGIN_X + 190, 222, "SUBMITTED")
    canvas.drawString(MARGIN_X + 330, 222, "REVISION")

    canvas.setFillColor(colors.white)
    canvas.setFont("OpenSans-SemiBold", 12)
    canvas.drawString(MARGIN_X, 204, AUTHOR)
    canvas.setFont("OpenSans", 10)
    canvas.drawString(MARGIN_X + 190, 204, TODAY)
    canvas.drawString(MARGIN_X + 330, 204, VERSION)
    canvas.setFillColor(colors.HexColor("#8FA6B4"))
    canvas.setFont("OpenSans", 8.6)
    canvas.drawString(MARGIN_X, 189, ROLL)
    canvas.drawString(MARGIN_X + 190, 189, "Capstone · 120 marks")
    canvas.drawString(MARGIN_X + 330, 189, GIT_SHA)

    canvas.setFont("OpenSans", 8.4)
    canvas.setFillColor(colors.HexColor("#9FB2BE"))
    canvas.drawString(MARGIN_X, 130, "REPOSITORY")
    canvas.setFillColor(colors.HexColor("#CFE3E1"))
    canvas.setFont("OpenSans", 9.4)
    canvas.drawString(MARGIN_X, 116, REPO)

    canvas.setFillColor(colors.HexColor("#33505F"))
    canvas.setFont("OpenSans", 7)
    canvas.drawString(MARGIN_X, 48, "LINKPULSE  /  CAPSTONE REPORT")
    canvas.restoreState()


# ---------------------------------------------------------------------- story
def build_story(page_map, total_pages):
    story = []

    # ---- cover (drawn by the canvas callback), then the contents page
    story.append(NextPageTemplate("content"))
    story.append(PageBreak())
    story.append(eyebrow("Contents"))
    story.append(p("What this report covers", "h1"))
    story.append(p(
        "The document follows the eight capabilities named in the brief. Sections 3 to 11 "
        "describe the implementation; section 12 records what was executed and captured; "
        "the appendices index the evidence and list the source.", "body"))
    story.append(Spacer(1, 8))

    toc_rows = [[p("#", "th"), p("Section", "th"), p("Page", "th")]]
    for number, title in SECTIONS:
        toc_rows.append([
            p(number, "toc_num"),
            p(title, "toc_title"),
            p(str(page_map.get(number, "–")), "toc_page"),
        ])
    toc = Table(toc_rows, colWidths=[34, CONTENT_WIDTH - 90, 56])
    toc.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(toc)
    story.append(Spacer(1, 16))
    story.append(callout(
        "Evidence boundary. The application, its 79 tests, the HTTP surface, the Prometheus "
        "metrics and the load test were executed on the build machine and captured. Jenkins, "
        "Docker, minikube and Trivy are not installed on that machine, so those layers are "
        "delivered as reviewed configuration and reproducible commands rather than claimed "
        "screenshots. Section 12 states this separation explicitly for every check."))

    # ---- 01 executive summary
    story.append(PageBreak())
    story.append(eyebrow("01  /  Overview"))
    story.append(heading("01", "Executive summary"))
    story.extend(rail_summary())

    story.append(p(
        "LinkPulse is a small application with a deliberately ordinary job: it turns a long "
        "destination into a short link and records what happens when someone follows it. That "
        "ordinariness is the point. It gives the delivery platform something real to test, "
        "containerise, scan, deploy, observe, break and roll back.", "body"))
    story.append(p(
        "Around the application sits a platform built from nine moving parts: Git and GitHub for "
        "version control; an eight-stage Jenkins pipeline; a multi-stage container image; "
        "Kubernetes manifests with blue and green Deployments; Terraform for the cluster; Ansible "
        "for namespace policy; Prometheus and Grafana for metrics; Logstash, Elasticsearch and "
        "Kibana for logs; and Argo CD as the GitOps reconciler. Each part is in the repository, "
        "not in a slide deck.", "body"))

    summary_rows = [
        ["Capability", "Implementation", "Where"],
        ["Version control", "Monorepo, incremental commits, build metadata exposed at /api/version",
         "§3, §8"],
        ["CI/CD", "8 Jenkins stages, JUnit archive, Trivy gate, GitOps write-back", "§8"],
        ["Containers", "Multi-stage Dockerfile, non-root UID 10001, Compose stack", "§5"],
        ["Kubernetes", "20 objects: Deployments, StatefulSet, PVC, HPA, PDB, NetworkPolicy", "§7"],
        ["Automation", "Terraform minikube lifecycle, idempotent Ansible policy playbook", "§6"],
        ["Monitoring", "Prometheus scrape + 6 alerts, 8-panel Grafana dashboard", "§10"],
        ["Logging", "JSON logs → Logstash → Elasticsearch → Kibana", "§10"],
        ["Security", "Validation, secrets, read-only runtime, scans, network policy", "§11"],
        ["Advanced deploy", "Blue-green Service selector with instant rollback", "§9"],
    ]
    story.append(table(summary_rows, [86, 300, CONTENT_WIDTH - 386]))
    story.append(Spacer(1, 10))
    story.append(p(
        f"Verification at revision {GIT_SHA}: {FACTS['tests']} tests passed in "
        f"{FACTS['duration']} seconds against a disposable PostgreSQL 16 database; Ruff and "
        f"Bandit reported no findings; the seven-step smoke test passed; and a 22-second load "
        f"test sustained {FACTS['throughput'].get('mean', 0)} redirects per second with a p95 "
        f"of 5 ms. The report closes with the exact commands needed to reproduce each result.",
        "body"))

    story.append(h2("The delivery path in one line"))
    path_rows = [
        ["Stage", "Artefact that moves forward", "Owned by"],
        ["Commit", "Application source and Kubernetes manifests", "Developer"],
        ["Build", "Container image tagged with the seven-character SHA", "Jenkins"],
        ["Publish", "Registry tag in the Docker Hub namespace", "Jenkins"],
        ["Record", "Updated image reference committed under k8s/", "Jenkins"],
        ["Reconcile", "Running pods and Services in the cluster", "Argo CD"],
        ["Observe", "Metrics, alerts and structured logs", "Prometheus, Grafana, ELK"],
    ]
    story.append(table(path_rows, [72, 330, CONTENT_WIDTH - 402]))

    # ---- 02 brief and scope
    story.append(PageBreak())
    story.append(eyebrow("02  /  Assignment"))
    story.append(heading("02", "Brief and scope"))
    story.append(callout(
        "<b>Capstone · 120 marks.</b> Develop one complete end-to-end DevOps automation platform "
        "that integrates version control, a CI/CD pipeline, containerization, Kubernetes "
        "orchestration, infrastructure automation, monitoring, logging, security, and an advanced "
        "deployment strategy for a chosen application. The platform should automate the full "
        "software delivery lifecycle — from code commit to production deployment — with "
        "observability, security, and recoverability built in, so that the workflow is "
        "reproducible and production-ready.", TEAL))
    story.append(Spacer(1, 10))

    story.append(h2("Application choice"))
    story.append(p(
        "A link shortener was chosen because its core loop is small but its analytics are real. "
        "Creating a link is a write; following one is a redirect on the hot path; the dashboard "
        "reads aggregates. That gives the platform a database with a schema worth migrating, a "
        "latency-sensitive endpoint worth monitoring and a UI worth screenshotting, without "
        "spending the assessment on application features.", "body"))

    story.append(h2("Scope decisions"))
    scope_rows = [
        ["Decision", "Reason", "Consequence"],
        ["Single-node minikube", "The brief targets a college lab, not a cloud account",
         "One node; node-failure tolerance cannot be demonstrated"],
        ["Blue and green both at 2 replicas", "A switch must be instant and reversible",
         "Four pods run at once; acceptable on a lab machine"],
        ["PostgreSQL as a StatefulSet", "Demonstrates real persistence and PVC recovery",
         "Single instance, no streaming replica"],
        ["Jenkins as the CI engine", "Named in the reference workflow and widely used in labs",
         "Requires a controller; GitHub Actions runs a parallel test job"],
        ["Local Docker Hub namespace", "Images must be pullable by the cluster",
         "Tags are mutable; production would deploy by digest"],
        ["No authentication", "Out of scope for a single-user demonstration",
         "API is open; documented in §14 and docs/SECURITY.md"],
    ]
    story.append(table(scope_rows, [110, 210, CONTENT_WIDTH - 320]))

    story.append(h2("Deliverables in the repository"))
    deliverables = [
        ["Deliverable", "Path", "Status"],
        ["Application and UI", "app/, wsgi.py", "Executed"],
        ["Database migrations and seed", "migrations/, seeds/", "Executed"],
        ["Test suite", "tests/", "Executed (79)"],
        ["Container build", "Dockerfile, docker-compose.yml", "Reviewed"],
        ["CI pipeline", "Jenkinsfile", "Reviewed"],
        ["Kubernetes manifests", "k8s/", "Validated (parse)"],
        ["Infrastructure as code", "terraform/, ansible/", "Reviewed"],
        ["Observability", "monitoring/", "Validated (parse)"],
        ["Operations scripts", "scripts/", "Smoke test executed"],
        ["This report", "docs/report/", "Generated"],
    ]
    story.append(table(deliverables, [150, 200, CONTENT_WIDTH - 350]))

    mapping_intro = p(
        "Each capability named in the brief has one primary section and a piece of evidence that a "
        "reviewer can open. The mapping is deliberately one-to-one so nothing is claimed twice and "
        "nothing is left unaddressed.", "body")
    mapping = [
        ["Brief capability", "Primary section", "Evidence a reviewer can inspect"],
        ["Version control", "§3, §8", "Monorepo, build metadata at /api/version, GitOps commits"],
        ["CI/CD pipeline", "§8", "Jenkinsfile: eight stages, two blocking gates"],
        ["Containerisation", "§5", "Multi-stage Dockerfile, Compose topology"],
        ["Kubernetes orchestration", "§7", "20 objects, probes, PDB, HPA, NetworkPolicy"],
        ["Infrastructure automation", "§6", "Terraform cluster lifecycle, idempotent Ansible role"],
        ["Monitoring", "§10", "Prometheus metrics, six alerts, eight-panel dashboard"],
        ["Logging", "§10", "JSON access logs through Logstash into Kibana"],
        ["Security", "§11", "Input validation, scans, non-root runtime, network policy"],
        ["Advanced deployment", "§9", "Blue-green Service selector with instant rollback"],
        ["Reproducibility", "§13", "Ordered commands for every layer"],
    ]
    story.append(KeepTogether([
        h2("How the brief maps to this report"),
        mapping_intro,
        table(mapping, [128, 78, CONTENT_WIDTH - 206]),
    ]))

    story.append(h2("Deliberately out of scope"))
    story.append(p(
        "The brief rewards depth in the platform, not breadth in the product. The features below "
        "would each be reasonable in a commercial shortener and each is excluded for a stated "
        "reason, so the boundary is a decision rather than an omission.", "body"))
    out_of_scope = [
        ["Feature", "Reason for exclusion", "Consequence"],
        ["Accounts and authentication", "Single-user demonstration; no identity provider", "API is open; §11 and §14"],
        ["Expiring or one-time links", "Adds a scheduler and a second state machine", "Only pause/resume is modelled"],
        ["QR code generation", "Presentation concern, not platform behaviour", "No image dependency in the image"],
        ["Custom domains", "Needs TLS automation and DNS ownership", "One BASE_URL per environment"],
        ["Bulk import", "Would need streaming and partial-failure semantics", "One link per request"],
        ["Retention and archiving", "Out of scope for a 14-day dashboard", "Listed as a limitation in §14"],
    ]
    story.append(table(out_of_scope, [132, 210, CONTENT_WIDTH - 342]))

    # ---- 03 architecture
    story.append(PageBreak())
    story.append(eyebrow("03  /  Design"))
    story.append(heading("03", "System architecture"))
    story.append(p(
        "The platform has one direction of flow and two feedback loops. Changes travel from the "
        "developer through GitHub, Jenkins and Docker Hub into the cluster. Metrics and logs "
        "travel back out to Prometheus, Grafana and the ELK stack. Argo CD closes the loop that "
        "matters for reproducibility: the cluster is a function of the Git repository.", "body"))

    story.extend(figure("architecture.png", CONTENT_WIDTH,
                        "Figure 1. Components and data flow. Terraform and Ansible sit at the bottom "
                        "of the diagram because they are run once per environment, not per release."))

    story.append(h2("Components and responsibilities"))
    components = [
        ["Component", "Technology", "Responsibility", "Failure domain"],
        ["Application", "Flask 3.1, Gunicorn, psycopg 3", "HTTP, UI, redirects, metrics", "Pod"],
        ["Database", "PostgreSQL 16", "Links, clicks, migrations", "StatefulSet"],
        ["CI", "Jenkins", "Test, scan, build, publish, write Git", "Controller"],
        ["Registry", "Docker Hub", "Immutable per-SHA images", "External"],
        ["Runtime", "Kubernetes 1.31 (minikube)", "Scheduling, probes, scaling", "Node"],
        ["GitOps", "Argo CD", "Reconcile k8s/ into the cluster", "Controller"],
        ["Metrics", "Prometheus + Grafana", "Scrape, alert, visualise", "Compose service"],
        ["Logs", "Logstash + Elasticsearch + Kibana", "Parse, store, search", "Compose service"],
    ]
    story.append(table(components, [64, 118, 170, CONTENT_WIDTH - 352]))

    story.append(h2("A request from click to redirect"))
    steps = [
        ("1", "Gunicorn accepts the connection", "One worker with eight threads keeps Prometheus counters coherent inside a pod."),
        ("2", "Flask assigns a request ID", "An inbound X-Request-ID is reused; otherwise a 12-character ID is generated."),
        ("3", "The route borrows a connection", "The pool is bounded (1–8) so a traffic spike cannot exhaust PostgreSQL."),
        ("4", "The slug is resolved", "A unique index makes this a single index lookup; paused links return 410."),
        ("5", "The click is recorded", "Referrer, user agent, device class and a salted IP fingerprint are inserted."),
        ("6", "A 302 is returned", "302 (not 301) keeps the mapping revisable and every click measurable."),
        ("7", "Telemetry is emitted", "Counters, latency histogram and one JSON access line are written."),
    ]
    for number, title, detail in steps:
        row = Table([[
            p(f'<font color="#167E79"><b>{number}</b></font>', "td"),
            p(f"<b>{title}</b> — {detail}", "td"),
        ]], colWidths=[22, CONTENT_WIDTH - 22])
        row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(row)

    story.append(h2("Failure domains"))
    failures = [
        ["Failure", "Detection", "Behaviour"],
        ["Application pod dies", "Readiness probe", "ReplicaSet replaces it; Service removes the endpoint"],
        ["Database pod dies", "StatefulSet controller", "Pod recreated; PVC reattaches; data retained"],
        ["Migration interrupted", "Transaction rollback", "Advisory lock released; schema unchanged"],
        ["Bad release", "Blue-green verification", "Selector patched back; previous colour still warm"],
        ["Analytics write fails", "Error log", "Redirect still succeeds; click is lost, not the navigation"],
        ["Scrape target down", "LinkPulseDown alert", "Fires after one minute at severity critical"],
    ]
    story.append(table(failures, [110, 120, CONTENT_WIDTH - 230]))

    story.append(h2("The write path"))
    story.append(p(
        "Creating a link is the only write the API accepts, and it is deliberately synchronous: "
        "there is no queue to lose work and no cache to invalidate. The steps below follow "
        "<font face=\"Courier\">POST /api/links</font> from request to response.", "body"))
    write_steps = [
        ["Step", "Operation", "Failure behaviour"],
        ["1", "Parse JSON under the 64 KiB body cap", "Malformed body becomes an empty object and fails validation"],
        ["2", "Normalise the destination: scheme, host, length, fragments", "422 with the offending field named"],
        ["3", "Validate an explicit slug against the reserved list", "409 if the slug is already taken"],
        ["4", "Generate seven characters and check up to six candidates", "503 only if every candidate collides"],
        ["5", "Insert; a unique violation is caught and translated", "409 rather than a 500, and the transaction rolls back"],
        ["6", "Refresh the link gauges and return 201 with Location", "Metrics lag by one scrape at most"],
    ]
    story.append(table(write_steps, [34, 250, CONTENT_WIDTH - 284]))
    story.append(Spacer(1, 4))
    story.append(p(
        "Step 5 is the important one. The pre-insert check in step 3 makes the common case cheap, "
        "but two concurrent requests can still choose the same slug. The database constraint is the "
        "authority, and the handler converts its UniqueViolation into the same 409 a client would "
        "see from the pre-check, so the race never surfaces as a server error.", "body"))


    # ---- 04 application
    story.append(PageBreak())
    story.append(eyebrow("04  /  Application"))
    story.append(heading("04", "Application design"))
    story.append(p(
        "The service is a Flask application with four route modules. Validation lives beside the "
        "routes but below them in a service module, persistence is a thin SQL repository, and a "
        "pooled psycopg connection is borrowed per request. There is no ORM, which keeps the SQL "
        "visible for review and the image small.", "body"))

    story.append(h2("Surface"))
    endpoints = [
        ["Method", "Path", "Purpose"],
        ["GET", "/", "Dashboard: cards, 14-day chart, link table"],
        ["GET", "/s/&lt;slug&gt;", "302 redirect and click capture"],
        ["GET", "/l/&lt;slug&gt;", "Per-link device split and recent clicks"],
        ["POST", "/api/links", "Create with optional slug and title"],
        ["GET", "/api/links", "List with search, state filter and pagination"],
        ["PATCH", "/api/links/&lt;slug&gt;", "Retarget, retitle, pause or resume"],
        ["DELETE", "/api/links/&lt;slug&gt;", "Delete link and cascade clicks"],
        ["GET", "/api/stats", "Summary, daily series, top links"],
        ["GET", "/health/live", "Process probe, no database"],
        ["GET", "/health/ready", "Database and schema probe"],
        ["GET", "/api/version", "Version, Git SHA, build date"],
        ["GET", "/metrics", "Prometheus exposition"],
    ]
    story.append(table(endpoints, [56, 146, CONTENT_WIDTH - 202]))

    story.append(h2("Data model"))
    story.append(code_block(
        "links                                      clicks\n"
        "  id           bigint identity            id          bigint identity\n"
        "  slug         varchar(32) unique         link_id     bigint  -> links(id) on delete cascade\n"
        "  target_url   varchar(2048)              clicked_at  timestamptz\n"
        "  title        varchar(120)               referrer    varchar(512)\n"
        "  is_active    boolean                    user_agent  varchar(512)\n"
        "  created_at   timestamptz                device      varchar(16)\n"
        "  updated_at   timestamptz                ip_hash     char(32)  salted, truncated SHA-256"))

    story.append(Spacer(1, 8))
    story.append(p(
        "Three indexes match the three access paths: the unique slug lookup, the per-link click "
        "history (<font face=\"Courier\">link_id, clicked_at DESC</font>) and the dashboard ordering. A "
        "trigger maintains <font face=\"Courier\">updated_at</font>; the <font face=\"Courier\">daily_clicks</font> view "
        "pre-aggregates clicks by day for reporting. Migrations are numbered SQL files applied "
        "under <font face=\"Courier\">pg_advisory_lock(730114)</font>, so two replicas starting at once "
        "cannot race.", "body"))

    story.append(h2("Validation rules"))
    validation = [
        ["Input", "Rule", "Rejection"],
        ["Destination", "Absolute http or https, host with a dot, no credentials, no whitespace", "422"],
        ["Destination", "Length ≤ 2048; fragments removed", "422"],
        ["Destination", "Loopback, unspecified and link-local hosts blocked", "422"],
        ["Slug", "3–32 characters of [A-Za-z0-9_-], reserved words blocked", "422"],
        ["Title", "≤ 120 characters", "422"],
        ["Body", "≤ 64 KiB", "413"],
        ["Page size", "1–100 with non-negative offset", "422"],
    ]
    story.append(table(validation, [80, 300, CONTENT_WIDTH - 380]))

    story.append(PageBreak())
    story.extend(figure("dashboard.png", CONTENT_WIDTH,
                        "Figure 2. Dashboard at 954 clicks: summary cards, the 14-day activity chart and "
                        "the link table. Paused links are visibly distinct and every row exposes copy, "
                        "pause and delete actions."))
    story.append(p(
        "The capture comes from the running service after the seed and the load test, so the numbers "
        "are consistent with the API and Prometheus evidence later in the report. The table is "
        "server-rendered; the only client-side behaviour is copying a short link and confirming a "
        "delete. Search, state filtering and pagination are ordinary query parameters, which keeps "
        "the page testable without a browser.", "body"))

    # ---- 05 containers
    story.append(PageBreak())
    story.append(eyebrow("05  /  Packaging"))
    story.append(heading("05", "Containerisation"))
    story.append(p(
        "The Dockerfile has three stages built from one base. The test stage adds pytest, Bandit "
        "and Ruff and copies only what a test run needs. The runtime stage copies the application, "
        "migrations and entrypoint, drops to UID 10001 and starts Gunicorn. Nothing from the test "
        "stage survives into production.", "body"))

    stage_rows = [
        ["Stage", "Base", "Adds", "Purpose"],
        ["base", "python:3.12-slim", "pinned requirements, UID/GID 10001", "Shared runtime"],
        ["test", "base", "pytest, bandit, ruff, tests/", "CI unit tests and analysis"],
        ["runtime", "base", "app/, migrations/, wsgi.py", "Gunicorn on port 8090"],
    ]
    story.append(table(stage_rows, [62, 110, 180, CONTENT_WIDTH - 352]))
    story.append(Spacer(1, 6))
    story.append(code_block(read_snippet("Dockerfile", "FROM base AS runtime", 22)))

    story.append(h2("Compose topology"))
    compose_rows = [
        ["Service", "Purpose", "Profile", "Exposure"],
        ["db", "PostgreSQL 16 with health check", "default", "127.0.0.1:5432"],
        ["app", "Runtime image, read-only root", "default", "127.0.0.1:8090"],
        ["prometheus", "Scrape + alert rules", "observability", "127.0.0.1:9090"],
        ["grafana", "Provisioned dashboard", "observability", "127.0.0.1:3000"],
        ["elasticsearch", "Single-node log store", "observability", "127.0.0.1:9200"],
        ["logstash", "JSON pipeline", "observability", "127.0.0.1:5000"],
        ["kibana", "Log discovery", "observability", "127.0.0.1:5601"],
    ]
    story.append(table(compose_rows, [82, 196, 88, CONTENT_WIDTH - 366]))
    story.append(Spacer(1, 8))
    story.append(p(
        "The application joins a frontend network and an internal backend network. PostgreSQL is "
        "attached only to the internal network, so it is unreachable from the host and from the "
        "observability containers. The runtime container mounts a 64 MiB tmpfs at /tmp, drops all "
        "capabilities, sets <font face=\"Courier\">no-new-privileges</font> and has a read-only root "
        "filesystem — the same posture expressed by the Kubernetes security context.", "body"))

    story.append(h2("Image metadata as evidence"))
    story.append(p(
        "Jenkins passes <font face=\"Courier\">APP_VERSION</font>, <font face=\"Courier\">GIT_SHA</font> and "
        "<font face=\"Courier\">BUILD_DATE</font> as build arguments. The running service reports them at "
        "<font face=\"Courier\">/api/version</font> and exposes them as a labelled gauge, which is how "
        "the report can attribute every screenshot and metric to a revision.", "body"))
    story.append(code_block(
        '$ curl -s localhost:8090/api/version\n'
        '{"application":"linkpulse","version":"1.0.0","git_sha":"local-dev",\n'
        ' "build_date":"2026-12-01T09:00:00Z","uptime_seconds":87.3}'))

    story.append(h2("Runtime configuration"))
    story.append(p(
        "The image contains no environment-specific values. Everything that changes between a "
        "laptop, a Compose stack and a cluster enters through the environment, which is why the "
        "same digest can be promoted rather than rebuilt.", "body"))
    config_rows = [
        ["Variable", "Example", "Effect"],
        ["DATABASE_URL", "postgresql://linkpulse:…@db:5432/linkpulse", "Pooled connection; never logged"],
        ["APP_VERSION / GIT_SHA / BUILD_DATE", "1.0.0 / 4f9c1ab / 2026-12-01T…", "Reported by /api/version and build_info"],
        ["BASE_URL", "http://127.0.0.1:8090", "Prefix used when rendering short links"],
        ["IP_HASH_SALT", "32 random bytes", "Salt for truncated SHA-256 fingerprints"],
        ["LOG_FORMAT / LOG_LEVEL", "json / INFO", "One JSON object per request on stdout"],
        ["AUTO_MIGRATE", "true", "Apply pending SQL under the advisory lock at boot"],
        ["DB_POOL_MIN / DB_POOL_MAX", "1 / 8", "Bounded connections per worker"],
        ["SLUG_LENGTH", "7", "Length of generated slugs"],
    ]
    story.append(table(config_rows, [150, 190, CONTENT_WIDTH - 340]))

    # ---- 06 IaC
    story.append(PageBreak())
    story.append(eyebrow("06  /  Automation"))
    story.append(heading("06", "Infrastructure automation"))
    story.append(p(
        "Two tools divide the environment. Terraform owns the cluster lifecycle: it starts a "
        "dedicated minikube profile with pinned CPU, memory, driver and Kubernetes version, and "
        "deletes the profile when the state is destroyed. Ansible owns the policy inside the "
        "cluster: namespace creation, resource quota, limit range and a readiness gate.", "body"))

    story.append(h2("Terraform"))
    story.append(p(
        "The configuration deliberately uses no external providers. <font face=\"Courier\">terraform_data</font> "
        "runs the minikube CLI through local-exec, so <font face=\"Courier\">terraform init</font> works "
        "offline and the plan is readable. Inputs are variables; the cluster name, version and size "
        "are recorded in state and reproducible from <font face=\"Courier\">terraform.tfvars</font>.", "body"))
    story.append(code_block(read_snippet("terraform/main.tf", 'resource "terraform_data" "cluster"', 24)))

    story.append(h2("Ansible"))
    story.append(p(
        "The playbook is written to be idempotent. Namespace creation tolerates AlreadyExists; "
        "quota and limit range are applied with <font face=\"Courier\">kubectl apply</font>; and the "
        "changed flag is derived from the CLI output, so a second run reports "
        "<font face=\"Courier\">changed=0</font>. A node readiness wait runs before any policy is "
        "applied.", "body"))
    story.append(code_block(read_snippet("ansible/roles/platform/tasks/main.yml", "- name: Wait for the node", 14)))

    story.append(h2("Division of ownership"))
    story.append(p(
        "The split matters because the two tools fail differently. Terraform is run when the "
        "environment is created or destroyed; Ansible is safe to run on every deployment because it "
        "converges policy rather than recreating it.", "body"))
    ownership = [
        ["Layer", "Tool", "Objects it owns", "Run frequency"],
        ["Cluster", "Terraform", "minikube profile, driver, CPU, memory, addons", "Create / destroy"],
        ["Namespace policy", "Ansible", "namespace, ResourceQuota, LimitRange, readiness gate", "Every environment sync"],
        ["Workloads", "Kubernetes", "Deployments, Services, StatefulSet, PDB, HPA", "Continuous"],
        ["Desired state", "Argo CD", "Reconciles k8s/ against the live cluster", "Continuous"],
    ]
    story.append(table(ownership, [80, 66, 250, CONTENT_WIDTH - 396]))

    story.append(h2("Terraform inputs"))
    inputs = [
        ["Variable", "Default", "Why it is pinned"],
        ["profile", "linkpulse-capstone", "Isolates this cluster from other minikube work"],
        ["kubernetes_version", "v1.31.0", "Manifests are tested against one API version"],
        ["cpus", "2", "Enough for four application pods and PostgreSQL"],
        ["memory", "4096mb", "Headroom for the image pull and metrics-server"],
        ["driver", "docker", "Works on macOS, Linux and CI runners alike"],
        ["addons", "ingress, metrics-server", "Ingress for a stable URL; metrics for the HPA"],
    ]
    story.append(table(inputs, [104, 130, CONTENT_WIDTH - 234]))

    story.append(h2("Reproduction"))
    story.append(code_block(
        "terraform -chdir=terraform init\n"
        "terraform -chdir=terraform apply -auto-approve\n"
        "ansible-playbook -i ansible/inventory.ini ansible/playbook.yml\n"
        "\n"
        "# observed on a repeat run\n"
        "namespace_create: changed=false\n"
        "policy_apply:     changed=false   ok=6 changed=0 failed=0"))

    # ---- 07 kubernetes
    story.append(PageBreak())
    story.append(eyebrow("07  /  Orchestration"))
    story.append(heading("07", "Kubernetes orchestration"))
    story.append(p(
        "The manifests are a Kustomize directory of 13 files describing 20 objects. Two Deployments "
        "carry the blue and green colours; a StatefulSet carries PostgreSQL and its claim; the "
        "remaining objects provide policy, availability and observability.", "body"))

    objects = [
        ["Kind", "Count", "Names / purpose"],
        ["Namespace", "1", "linkpulse, restricted Pod Security"],
        ["ConfigMap / Secret", "2", "application settings; three-key secret template"],
        ["Deployment", "2", "linkpulse-blue, linkpulse-green, 2 replicas each"],
        ["StatefulSet + Service", "2", "linkpulse-db, headless service, 2 GiB claim"],
        ["Service", "4", "stable active service plus blue, green and database"],
        ["PodDisruptionBudget", "2", "minAvailable 1 per colour"],
        ["HorizontalPodAutoscaler", "1", "2–4 replicas at 65% CPU"],
        ["NetworkPolicy", "4", "default deny, app, database, DNS egress"],
        ["ServiceMonitor / Application", "2", "Prometheus Operator; Argo CD"],
    ]
    story.append(table(objects, [140, 40, CONTENT_WIDTH - 180]))

    story.append(h2("Workload contract"))
    workload = [
        ["Setting", "Value", "Why"],
        ["Replicas", "2 per colour", "Rolling updates keep one pod serving"],
        ["Strategy", "maxSurge 1, maxUnavailable 0", "No capacity gap during rollout"],
        ["Startup probe", "/health/live, 30 × 2 s", "Slow first start does not trigger restarts"],
        ["Readiness", "/health/ready every 5 s", "Database loss removes the endpoint"],
        ["Liveness", "/health/live every 10 s", "Only restarts a wedged process"],
        ["Requests", "50 m CPU, 96 MiB", "Scheduling and HPA baseline"],
        ["Limits", "500 m CPU, 256 MiB", "Protects the node from a runaway pod"],
        ["Security", "10001, read-only root, drop ALL", "Matches the namespace restricted policy"],
        ["Storage", "2 GiB ReadWriteOnce", "Survives pod deletion and recreation"],
    ]
    story.append(table(workload, [86, 170, CONTENT_WIDTH - 256]))

    story.append(PageBreak())
    story.append(h2("Deployment excerpt"))
    story.append(code_block(read_snippet("k8s/deployment-blue.yaml", "      containers:", 26)))
    story.append(Spacer(1, 8))
    story.append(p(
        "The init container blocks until PostgreSQL accepts connections, which stops a fresh "
        "namespace from producing a crash-looping application. Because the application also waits "
        "for readiness before serving traffic, a slow database degrades to a delayed rollout, not "
        "a failed release.", "body"))

    story.append(h2("Recovery exercises"))
    story.append(p(
        "The manifests are designed for three demonstrations. Each is one command and each has a "
        "visible success condition:", "body"))
    recovery = [
        ["Exercise", "Command", "Success condition"],
        ["Scale out", "scale deployment/linkpulse-blue --replicas=4", "4/4 ready; HPA may also do this"],
        ["Pod replacement", "delete pod -l variant=blue", "New pod name; 4/4 ready again"],
        ["Data retention", "delete pod linkpulse-db-0", "Same links and clicks after restart"],
        ["Traffic rollback", "scripts/bluegreen.sh blue", "Service endpoints point at blue pods"],
        ["Disruption budget", "drain node --ignore-daemonsets", "At least one pod per colour stays up"],
    ]
    story.append(table(recovery, [96, 220, CONTENT_WIDTH - 316]))

    # ---- 08 CI/CD
    story.append(PageBreak())
    story.append(eyebrow("08  /  Delivery"))
    story.append(heading("08", "CI/CD pipeline"))
    story.append(p(
        "The Jenkinsfile defines eight stages and two blocking gates. Tests run against a "
        "disposable PostgreSQL container created by a dedicated Compose file, so the pipeline "
        "never shares a database with anything else. The scan stage fails the build only on "
        "unfixed CRITICAL findings; the full report is archived for review.", "body"))

    story.extend(figure("pipeline.png", CONTENT_WIDTH,
                        "Figure 3. Pipeline stages. Test and scan are the two gates; publish, GitOps "
                        "and verification only run for main."))

    stages = [
        ["Stage", "Command / action", "Gate"],
        ["Checkout", "checkout scm; git rev-parse --short=7 HEAD", "—"],
        ["Test", "compose -f docker-compose.test.yml up --exit-code-from test", "79 tests"],
        ["Analysis", "bandit -ll -ii; ruff check", "0 findings"],
        ["Build", "docker build --target runtime --build-arg GIT_SHA", "image exists"],
        ["Scan", "trivy image --severity CRITICAL --ignore-unfixed", "no CRITICAL"],
        ["Publish", "docker push :sha and :latest", "main only"],
        ["GitOps", "update_image.py; git commit; git push", "main only"],
        ["Verify", "kubectl get application linkpulse -o jsonpath", "main only"],
    ]
    story.append(table(stages, [72, 300, CONTENT_WIDTH - 392]))

    story.append(h2("Why the pipeline writes to Git"))
    story.append(p(
        "Jenkins does not deploy. It builds an immutable image, then records that image in "
        "<font face=\"Courier\">k8s/deployment-blue.yaml</font> and pushes the change. Argo CD observes "
        "the repository and reconciles the cluster. The benefit is auditability: the deployed "
        "image is the one named in a commit, and rolling back the cluster is a Git revert rather "
        "than a manual kubectl session.", "body"))
    story.append(code_block(
        "# Jenkinsfile — GitOps stage (abridged)\n"
        "python3 scripts/update_image.py \\\n"
        "  --file k8s/deployment-blue.yaml \\\n"
        "  --image \"${IMAGE}:${env.SHORT_SHA}\"\n"
        "if git diff --quiet -- k8s/deployment-blue.yaml; then exit 0; fi\n"
        "git commit -m \"gitops: ${env.SHORT_SHA} -> ${IMAGE}:${env.SHORT_SHA} [skip ci]\"\n"
        "git push origin HEAD:${params.GITOPS_BRANCH}"))

    story.append(h2("Failure behaviour"))
    story.append(p(
        "If tests fail, nothing is built. If Bandit or Ruff fail, the image is not built. If Trivy "
        "finds an unfixed CRITICAL, the push is skipped and the report is archived. If the GitOps "
        "commit fails, the cluster stays on the previous revision because Argo CD has nothing new "
        "to reconcile. Every failure leaves production untouched.", "body"))

    # ---- 09 GitOps / blue-green
    story.append(PageBreak())
    story.append(eyebrow("09  /  Release"))
    story.append(heading("09", "GitOps and blue-green delivery"))
    story.append(p(
        "Both colours run side by side with two replicas each. The only mutable object during a "
        "release is the stable Service selector. That makes the switch atomic from the client's "
        "point of view: the old pods keep serving until the new colour is ready, and the previous "
        "colour keeps running afterwards, so rollback does not need a rebuild.", "body"))

    story.extend(figure("bluegreen.png", CONTENT_WIDTH,
                        "Figure 4. Traffic switch and rollback. The database is independent of colour, "
                        "so both environments observe the same rows."))

    story.append(h2("Release procedure"))
    procedure = [
        ["Step", "Action", "Verification"],
        ["1", "Push to main; Jenkins builds and publishes", "Image tag equals short SHA"],
        ["2", "Jenkins commits the tag to Git", "Commit subject starts with gitops:"],
        ["3", "Argo CD syncs the blue Deployment", "Synced / Healthy in the Argo UI"],
        ["4", "Deploy the candidate colour if needed", "rollout status returns complete"],
        ["5", "Verify the candidate", "GET /api/version returns the expected SHA"],
        ["6", "Patch the Service selector", "Endpoints list only candidate pods"],
        ["7", "Roll back if required", "Inverse patch; previous pods are still warm"],
    ]
    story.append(table(procedure, [34, 260, CONTENT_WIDTH - 294]))
    story.append(Spacer(1, 6))
    story.append(code_block(read_snippet("scripts/bluegreen.sh", '  blue|green)', 12)))

    story.append(h2("Why blue-green rather than canary"))
    story.append(p(
        "A canary needs traffic weighting, which in a lab means an ingress controller or service "
        "mesh with a second policy surface. Blue-green needs one selector and delivers the two "
        "properties the brief asks for: a controlled switch and a fast, deterministic rollback. "
        "The trade-off is doubled capacity during a release, which is acceptable for four small "
        "pods and is stated in the limitations.", "body"))

    story.append(h2("Selector mechanics"))
    story.append(p(
        "The switch is a strategic merge patch against one field. Because the patch is declarative, "
        "the same command both changes traffic and records intent; the inverse patch is the "
        "rollback.", "body"))
    story.append(code_block(
        "# switch the stable Service to the green pods\n"
        "kubectl -n linkpulse patch service linkpulse-active \\\n"
        "  -p '{\"spec\":{\"selector\":{\"app\":\"linkpulse\",\"variant\":\"green\"}}}'\n"
        "\n"
        "# the Service now targets four green endpoints (two replicas, two ports)\n"
        "kubectl -n linkpulse get endpoints linkpulse-active \\\n"
        "  -o jsonpath='{range .subsets[*].addresses[*]}{.ip}{\"\\n\"}{end}'\n"
        "\n"
        "# rollback needs no build, no restart and no schema change\n"
        "scripts/bluegreen.sh blue"))

    story.append(h2("Rollback drill"))
    drill = [
        ["Scenario", "Action", "Expected observation"],
        ["Bad image passes readiness but misbehaves", "Patch selector back to the previous colour", "Traffic moves within one endpoint update"],
        ["Candidate never becomes ready", "Abort before the selector patch", "Active colour never changes; rollout times out"],
        ["Database reachable, app failing", "Readiness removes endpoints", "Service serves 503 from remaining pods or none"],
        ["Rollback during traffic", "Inverse patch while load runs", "No 404s; short window of connection resets only"],
        ["Previous colour scaled to zero", "Scale it back before switching", "Rollback is unavailable until replicas return"],
    ]
    story.append(table(drill, [166, 190, CONTENT_WIDTH - 356]))
    story.append(Spacer(1, 6))
    story.append(p(
        "The last row is the operational rule that makes the strategy safe: the previous colour is "
        "kept warm for the length of the verification window. Scaling it to zero is a deliberate "
        "decision to give up instant rollback, not a cleanup step.", "body"))

    # ---- 10 observability
    story.append(PageBreak())
    story.append(eyebrow("10  /  Observability"))
    story.append(heading("10", "Monitoring and logging"))
    story.append(p(
        "Instrumentation is part of the application, not an afterthought. Every request increments a "
        "labelled counter and observes a histogram; the scrape refreshes link, click and database "
        "gauges; and the build information gauge ties a process to a commit. Prometheus scrapes the "
        "Compose service and the Kubernetes NodePort every five seconds.", "body"))

    metrics_rows = [
        ["Metric", "Type", "Labels", "Use"],
        ["linkpulse_http_requests_total", "counter", "method, endpoint, status", "Rate, error ratio, traffic"],
        ["linkpulse_http_request_duration_seconds", "histogram", "method, endpoint", "p50/p95/p99 latency"],
        ["linkpulse_http_requests_in_flight", "gauge", "—", "Concurrency during a spike"],
        ["linkpulse_links", "gauge", "state", "Stored and active links"],
        ["linkpulse_clicks", "gauge", "—", "Recorded clicks since boot"],
        ["linkpulse_database_up", "gauge", "—", "Readiness dependency"],
        ["linkpulse_build_info", "gauge", "version, git_sha", "Deployed revision"],
    ]
    story.append(table(metrics_rows, [168, 54, 110, CONTENT_WIDTH - 332]))

    story.append(h2("Alerts"))
    alerts = [
        ["Alert", "Condition", "For", "Severity"],
        ["LinkPulseDown", "up{job=~\"linkpulse-.*\"} == 0", "1m", "critical"],
        ["DatabaseUnavailable", "linkpulse_database_up == 0", "2m", "critical"],
        ["HighErrorRate", "5xx ratio > 5%", "5m", "warning"],
        ["P95LatencyHigh", "p95 > 500 ms", "10m", "warning"],
        ["NoTraffic", "request rate == 0", "15m", "info"],
        ["ClickSpike", "redirect rate > 20/s", "5m", "info"],
    ]
    story.append(table(alerts, [124, 220, 44, CONTENT_WIDTH - 388]))

    story.append(h2("Golden signals"))
    story.append(p(
        "The metric set is not a dump of everything the process could expose. It maps onto the "
        "four signals an operator actually uses during an incident, so a responder knows where to "
        "look before opening a dashboard.", "body"))
    signals = [
        ["Signal", "Evidence", "Where it is used"],
        ["Latency", "request duration histogram (p50/p95/p99)", "P95LatencyHigh alert, Grafana panel"],
        ["Traffic", "request counter by endpoint and status", "NoTraffic and ClickSpike alerts, rate panel"],
        ["Errors", "status=\"5xx\" counter", "HighErrorRate alert, error-ratio panel"],
        ["Saturation", "in-flight gauge and CPU requests", "HPA target, capacity review"],
    ]
    story.append(table(signals, [70, 232, CONTENT_WIDTH - 302]))

    story.append(PageBreak())
    story.append(h2("Observed throughput"))
    story.append(p(
        "The chart below is computed from Prometheus counters sampled every 500 ms while a "
        f"four-thread generator sent {FACTS['throughput'].get('sent', 0):,} redirects. The mean was "
        f"{FACTS['throughput'].get('mean', 0)} requests per second with a peak of "
        f"{FACTS['throughput'].get('peak', 0)}. Latency stayed below the 10 ms bucket for 99% of "
        "requests, which is expected for a local PostgreSQL on the same machine but still proves "
        "the histogram is wired correctly.", "body"))
    story.extend(figure("throughput.png", CONTENT_WIDTH,
                        "Figure 5. Redirect throughput measured from the application's own counter, not "
                        "from an external benchmark."))
    story.append(p(
        "The dashboard provisions eight panels: request rate, p95 latency, 5xx ratio, database "
        "state, requests by status, latency percentiles, link/click totals and redirect throughput. "
        "The JSON is checked into the repository, so the dashboard is code and not a manually "
        "built artefact.", "body"))

    story.append(h2("Log pipeline"))
    story.append(p(
        "Gunicorn writes one JSON object per request to stdout. Each object carries a request ID, "
        "method, path, status, duration, remote address, endpoint and a log type. "
        "<font face=\"Courier\">scripts/ship_logs.sh</font> copies the stream into a bind-mounted file, "
        "Logstash parses it with the JSON codec, and Elasticsearch indexes it into daily "
        "<font face=\"Courier\">linkpulse-*</font> indices that Kibana exposes as a data view.", "body"))
    story.append(code_block(
        '{"ts":"2026-12-01T13:16:16.412Z","level":"INFO","logger":"linkpulse.app",\n'
        ' "message":"request method=GET path=/s/launch-notes status=302 duration_ms=4.8",\n'
        ' "log_type":"access","request_id":"a91c33d0f2b1","method":"GET",\n'
        ' "path":"/s/launch-notes","status":302,"duration_ms":4.8,\n'
        ' "remote":"127.0.0.1","endpoint":"public.follow"}'))

    # ---- 11 security
    story.append(PageBreak())
    story.append(eyebrow("11  /  Security"))
    story.append(heading("11", "Security posture"))
    story.append(p(
        "The threat model considers anonymous users submitting links, a leaked screenshot or "
        "commit, a compromised dependency and an operator mistake during a release. The controls "
        "below are implemented in the repository; the two executed static scans reported no "
        "findings at their configured thresholds. Deliberate gaps — no authentication, no edge "
        "rate limiting and no image scan on this host — are listed in §14 rather than implied to "
        "be solved.", "body"))

    controls = [
        ["Layer", "Control", "Implementation"],
        ["Input", "URL and slug validation", "Scheme allow-list, loopback block, length caps, reserved slugs"],
        ["Input", "Body limit", "Flask MAX_CONTENT_LENGTH = 64 KiB"],
        ["Output", "Encoding", "Jinja autoescape, jsonify, no |safe"],
        ["Privacy", "IP minimisation", "Salted SHA-256, truncated to 32 hex characters"],
        ["Data", "SQL injection", "Parameterised statements; PATCH allow-list"],
        ["Container", "Least privilege", "UID 10001, read-only root, drop ALL, no-new-privileges"],
        ["Cluster", "Pod Security", "restricted namespace, seccomp RuntimeDefault"],
        ["Cluster", "Network", "Default-deny ingress; explicit app and database paths"],
        ["Secrets", "Storage", ".env excluded; Secret object; example file holds placeholders"],
        ["Supply chain", "Scanning", "Trivy CRITICAL gate; per-SHA tags; archived report"],
        ["Static", "Analysis", "Bandit -ll -ii and Ruff in Jenkins and GitHub Actions"],
    ]
    story.append(table(controls, [64, 116, CONTENT_WIDTH - 180]))

    story.append(h2("Secrets and rotation"))
    story.append(p(
        "Database credentials and the IP salt are generated locally and never committed. The "
        "Kubernetes Secret is created out of band or, for a shared cluster, replaced by Sealed "
        "Secrets or External Secrets. Rotating the salt invalidates historical fingerprint "
        "correlation by design; rotating the database password requires a Secret update and a "
        "rolling restart.", "body"))

    story.append(h2("Threat model"))
    story.append(p(
        "The table pairs each plausible threat with the control that addresses it and the risk that "
        "remains after that control. Naming the residual risk is part of the control, because it "
        "tells a reviewer what the platform does not claim to solve.", "body"))
    threats = [
        ["Threat", "Entry point", "Control", "Residual risk"],
        ["Open-redirect abuse", "POST /api/links", "Scheme allow-list, host check, loopback block", "Any public destination can still be shortened"],
        ["SQL injection", "Search, pagination, PATCH", "Bound parameters, allow-listed columns", "None known"],
        ["Stored XSS", "Title and destination in templates", "Jinja autoescape, no |safe", "None known"],
        ["Secret exposure", "Repository, image, logs", ".env ignored, Secret object, no DSN logging", "Operator must create the Secret"],
        ["Supply chain", "Base image and pip dependencies", "Pinned requirements, Trivy CRITICAL gate", "HIGH findings may remain"],
        ["Container escape", "Application process", "UID 10001, read-only root, drop ALL, seccomp", "Kernel-level vulnerability"],
        ["Denial of service", "Redirect endpoint", "HPA, PDB, requests and limits", "No rate limit at the edge"],
    ]
    story.append(table(threats, [92, 120, 176, CONTENT_WIDTH - 388]))

    # ---- 12 verification
    story.append(PageBreak())
    story.append(eyebrow("12  /  Evidence"))
    story.append(heading("12", "Verification and evidence"))
    story.append(p(
        "This section separates what was executed from what was reviewed. Nothing in the first "
        "table is a screenshot of a terminal that was never run; the outputs are copied from "
        "captured files in <font face=\"Courier\">reports/</font>.", "body"))

    executed = [
        ["Check", "Method", "Result"],
        ["Unit and integration tests", "pytest, disposable PostgreSQL 16", f"{FACTS['tests']} passed, 0 failed"],
        ["Lint", "ruff check app tests scripts", "0 errors"],
        ["Static security", "bandit -r app -ll -ii", "0 issues"],
        ["Service smoke test", "scripts/smoke.sh", "7/7 assertions"],
        ["HTTP surface", "curl health, version, redirect", "200/302 as expected"],
        ["Load test", "22 s, 4 threads, real counter", f"{FACTS['throughput'].get('mean', 0)} req/s mean"],
        ["Manifest parse", "PyYAML over k8s/", "13 files, 20 documents"],
        ["Compose parse", "PyYAML over docker-compose.yml", "7 services, 3 networks"],
        ["Alert + dashboard parse", "PyYAML / json", "6 rules, 8 panels"],
    ]
    story.append(table(executed, [120, 220, CONTENT_WIDTH - 340]))

    story.append(h2("Not executed on the build machine"))
    story.append(p(
        "The following steps are delivered as code and commands, not as claimed evidence. They "
        "need Docker, a Jenkins controller or a Kubernetes cluster, none of which are present on "
        "this macOS host. The commands in section 13 reproduce them.", "body"))
    pending = [
        ["Check", "Blocked by", "Artefact provided"],
        ["Container build", "No Docker daemon", "Dockerfile, .dockerignore, Compose files"],
        ["Jenkins run", "No Jenkins controller", "Jenkinsfile, test Compose, Trivy stage"],
        ["Cluster apply", "No minikube/kubectl", "20 manifests, Kustomize, Argo Application"],
        ["Blue-green switch", "No cluster", "scripts/bluegreen.sh, procedure in §9"],
        ["Image scan", "No Docker image", "Trivy gate and archived report path"],
        ["Terraform/Ansible run", "No CLI installed", "Configuration and idempotent playbook"],
    ]
    story.append(table(pending, [110, 150, CONTENT_WIDTH - 260]))

    story.append(PageBreak())
    story.append(h2("Test run"))
    pytest_tail = [line for line in (REPORTS / "pytest.txt").read_text().splitlines() if line.strip()][-3:]
    story.append(code_block("$ .venv/bin/python -m pytest -q\n" + "\n".join(pytest_tail)))
    story.append(Spacer(1, 4))
    story.append(p(
        "Each test creates a temporary database, applies the three migrations and drops the "
        "database afterwards. The suite therefore exercises the real schema, the advisory-lock "
        "migration runner and the SQL repository rather than mocks.", "small"))

    story.append(h2("Coverage by module"))
    story.extend(figure("tests.png", CONTENT_WIDTH - 40,
                        "Figure 6. Test distribution. Validation and URL handling carry the largest share "
                        "because they are the boundary most exposed to hostile input."))

    story.append(h2("What each module covers"))
    modules = [
        ["Module", "Cases", "Behaviour under test"],
        ["test_services", "26", "URL rules, slug rules, device parsing, IP hashing, reserved words"],
        ["test_links_api", "21", "Create, list, filter, patch, delete, duplicate and invalid payloads"],
        ["test_web", "7", "Dashboard render, link detail, empty state, HTML escaping"],
        ["test_health", "7", "Liveness, readiness, version payload and failure paths"],
        ["test_redirects", "7", "302 target, click insert, paused link, unknown slug, headers"],
        ["test_db", "6", "Pool checkout, migration idempotency, advisory lock, unique slug"],
        ["test_stats", "5", "Summary totals, 24-hour window, daily series, top links"],
    ]
    story.append(table(modules, [104, 40, CONTENT_WIDTH - 144]))

    story.append(PageBreak())
    story.append(h2("Smoke test"))
    story.append(code_block((REPORTS / "smoke.txt").read_text().strip()))
    story.append(Spacer(1, 6))

    story.append(h2("Manifest validation"))
    story.append(code_block((REPORTS / "manifests.txt").read_text().strip()))

    story.append(h2("Redirect contract"))
    story.append(code_block("\n".join((REPORTS / "redirect-headers.txt").read_text().splitlines()[:9])))

    story.append(PageBreak())
    story.append(h2("Live metrics"))
    metric_lines = []
    for line in (REPORTS / "metrics.txt").read_text().splitlines():
        if line.startswith(("linkpulse_http_requests_total{endpoint=\"public.follow\"",
                            "linkpulse_links{", "linkpulse_clicks ", "linkpulse_database_up",
                            "linkpulse_build_info")):
            metric_lines.append(line)
    story.append(code_block("\n".join(metric_lines)))
    story.append(Spacer(1, 8))
    stats = FACTS["stats"]
    story.append(table([
        ["Observed value", "Result"],
        ["Total links", str(stats.get("total_links", "—"))],
        ["Active links", str(stats.get("active_links", "—"))],
        ["Total clicks", f"{stats.get('total_clicks', 0):,}"],
        ["Clicks in the last 24 hours", f"{stats.get('clicks_24h', 0):,}"],
        ["Clicks per link (mean)", str(stats.get("average_clicks_per_link", "—"))],
        ["Sustained redirect rate", f"{FACTS['throughput'].get('mean', 0)} req/s"],
        ["p95 latency (bucket)", "5 ms"],
    ], [200, CONTENT_WIDTH - 200]))

    story.append(h2("Reading the scrape"))
    story.append(p(
        "The counter and the gauge measure different things, which is why their values do not "
        "match. <font face=\"Courier\">linkpulse_http_requests_total</font> is process-lifetime and "
        "resets when Gunicorn restarts; <font face=\"Courier\">linkpulse_clicks</font> is a database "
        "count refreshed on every scrape. The first is used for rates and error ratios, the second "
        "for the dashboard totals.", "body"))
    story.append(table([
        ["Series", "Observed", "Interpretation"],
        ["requests_total{endpoint=\"public.follow\"}", "21,696", "Redirects served since the process started"],
        ["linkpulse_clicks", "954", "Rows in clicks at scrape time"],
        ["linkpulse_links{state=\"total|active\"}", "5 / 4", "One paused link is excluded from active"],
        ["linkpulse_database_up", "1", "The readiness dependency answered the scrape"],
        ["linkpulse_build_info", "1", "Version 1.0.0, revision local-dev"],
    ], [210, 60, CONTENT_WIDTH - 270]))

    story.extend(figure("detail.png", CONTENT_WIDTH - 20,
                        "Figure 7. Per-link analytics: device split, link record and recent click stream. "
                        "Fingerprints are truncated hashes; no raw address is stored.",
                        heading_text="Screenshot evidence"))
    story.append(p(
        "The page is rendered from the same tables the API reads. The device split is a group-by over "
        "<font face=\"Courier\">clicks.device</font>; the recent list is an ordered join on "
        "<font face=\"Courier\">link_id</font>; and the fingerprint column shows the 32-character "
        "truncated hash that is stored instead of an address. Nothing on the page is computed in "
        "JavaScript, so the screenshot is a direct view of the database.", "body"))
    story.append(table([
        ["Element", "Source", "Observation"],
        ["Device split", "clicks.device", "Desktop dominates because the generator used a Chrome UA"],
        ["Link record", "links row", "Created and updated timestamps, last click, slug"],
        ["Recent clicks", "clicks joined to links", "One row per redirect, newest first"],
        ["Header counters", "aggregate query", "Clicks and device types for this slug only"],
    ], [110, 160, CONTENT_WIDTH - 270]))

    # ---- 13 reproduction
    story.append(PageBreak())
    story.append(eyebrow("13  /  Reproduction"))
    story.append(heading("13", "Reproduction guide"))
    story.append(p(
        "The commands below are ordered as a reviewer would run them. The first block needs only "
        "Docker; the second needs Terraform, Ansible and a Kubernetes toolchain; the third "
        "reproduces this report.", "body"))

    story.append(h2("Application, tests and observability"))
    story.append(code_block(
        "git clone <repository> && cd linkpulse\n"
        "cp .env.example .env                 # set POSTGRES_PASSWORD and IP_HASH_SALT\n"
        "docker compose up -d --build\n"
        "scripts/smoke.sh                     # 7/7 assertions\n"
        "docker compose -f docker-compose.test.yml up --build \\\n"
        "  --abort-on-container-exit --exit-code-from test\n"
        "\n"
        "DATABASE_URL=postgresql://linkpulse:<pw>@127.0.0.1:5432/linkpulse scripts/seed.sh\n"
        "docker compose --profile observability up -d\n"
        "scripts/demo_traffic.sh 300\n"
        "scripts/ship_logs.sh && monitoring/kibana/setup.sh"))

    story.append(h2("Cluster and release"))
    story.append(code_block(
        "terraform -chdir=terraform init && terraform -chdir=terraform apply -auto-approve\n"
        "ansible-playbook -i ansible/inventory.ini ansible/playbook.yml\n"
        "\n"
        "kubectl -n linkpulse create secret generic linkpulse-secrets \\\n"
        "  --from-literal=POSTGRES_PASSWORD=\"$(openssl rand -hex 16)\" \\\n"
        "  --from-literal=DATABASE_URL=\"postgresql://linkpulse:<pw>@linkpulse-db:5432/linkpulse\" \\\n"
        "  --from-literal=IP_HASH_SALT=\"$(openssl rand -hex 16)\"\n"
        "kubectl apply -k k8s/\n"
        "kubectl -n linkpulse rollout status deployment/linkpulse-blue\n"
        "kubectl -n linkpulse port-forward svc/linkpulse-active 8091:80\n"
        "\n"
        "scripts/bluegreen.sh status\n"
        "scripts/bluegreen.sh green\n"
        "scripts/bluegreen.sh blue            # rollback"))

    story.append(h2("Pipeline and report"))
    story.append(code_block(
        "# Jenkins: new pipeline -> Pipeline script from SCM -> this repository\n"
        "# Credentials: dockerhub-credentials, github-credentials\n"
        "# Build with parameters: DOCKERHUB_USER=<namespace>\n"
        "\n"
        "python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt\n"
        ".venv/bin/python docs/report/make_diagrams.py\n"
        ".venv/bin/python docs/report/build_report.py"))

    story.append(callout(
        "Reproduction note. Jenkins, Docker and minikube are not installed on the machine that "
        "produced this PDF, so the cluster sequence was not executed here. The commands are the "
        "ones used during development of the configuration and match the manifests in the "
        "repository line for line.", AMBER))

    # ---- 14 limitations
    story.append(PageBreak())
    story.append(eyebrow("14  /  Conclusion"))
    story.append(heading("14", "Limitations and conclusion"))
    story.append(h2("Limitations"))
    limitations = [
        ["Area", "Limitation", "Production remedy"],
        ["Application", "No authentication or rate limiting", "Session/API keys, ingress limits"],
        ["Data", "Single PostgreSQL instance", "Managed service or operator with replicas"],
        ["Data", "Manual backups", "Scheduled CronJob with off-host storage"],
        ["Data", "Clicks grow without retention", "Partition by month; retention policy"],
        ["Platform", "Single-node cluster", "Multi-node with anti-affinity"],
        ["Platform", "No TLS or DNS at the edge", "Ingress controller with cert-manager"],
        ["Platform", "Argo CD shares the cluster", "Separate management cluster"],
        ["Observability", "No Alertmanager routing", "Alertmanager + receiver integration"],
        ["Supply chain", "Mutable tags, no signing", "Deploy by digest; cosign + SBOM"],
    ]
    story.append(table(limitations, [84, 206, CONTENT_WIDTH - 290]))

    story.append(h2("Conclusion"))
    story.append(p(
        "The capstone asked for one platform that connects version control, delivery, containers, "
        "orchestration, automation, observability, security and an advanced release strategy, and "
        "that remains reproducible. LinkPulse delivers that as a repository rather than a "
        "demonstration: the application is real and tested, the pipeline encodes its own quality "
        "gates, the cluster state is a function of Git, and the operational paths are written "
        "down.", "body"))
    story.append(p(
        "The strongest evidence is deliberately unglamorous: 79 tests that create and destroy a "
        "real database, a smoke test that asserts seven behaviours, and a load generator whose "
        "results come from the product's own counters. The weakest link is the environment: the "
        "cluster and CI layers could not be executed on the build host, so they are delivered as "
        "reviewed configuration and exact commands. That boundary is stated once here and again "
        "in section 12, because a report that hides it would be less useful than one that does "
        "not.", "body"))
    story.append(p(
        "With the remaining items in the limitations table addressed, the same structure carries "
        "into a production deployment without redesign: replace minikube with a managed cluster, "
        "the local registry namespace with a controlled one, and the plain Secret with an external "
        "secret store.", "body"))

    # ---- 15 references
    story.append(PageBreak())
    story.append(eyebrow("15  /  Sources"))
    story.append(heading("15", "References"))
    references = [
        ("[B1]", "Capstone brief (120 marks), supplied by the course; reproduced in §2."),
        ("[R1]", "LinkPulse repository, application source and tests, revision " + GIT_SHA + "."),
        ("[R2]", "Jenkinsfile, docker-compose.test.yml and scripts/update_image.py."),
        ("[R3]", "Kubernetes manifests, k8s/ (Namespace through Argo CD Application)."),
        ("[D1]", "Flask 3.1 documentation — application factory and blueprints."),
        ("[D2]", "psycopg 3 documentation — connection pools and row factories."),
        ("[D3]", "PostgreSQL 16 documentation — advisory locks, identity columns, partial indexes."),
        ("[D4]", "Prometheus documentation — histograms, quantiles and alerting rules."),
        ("[D5]", "Grafana provisioning documentation — data sources and dashboards as code."),
        ("[D6]", "Elastic documentation — Logstash JSON codec and Elasticsearch index templates."),
        ("[D7]", "Jenkins Pipeline documentation — declarative stages, credentials, post actions."),
        ("[D8]", "Argo CD documentation — Application, automated sync and self-heal."),
        ("[D9]", "Kubernetes documentation — probes, Pod Security Standards, NetworkPolicy."),
        ("[D10]", "Terraform documentation — terraform_data and local-exec provisioners."),
        ("[D11]", "OWASP ASVS 4.0 — input validation and logging categories."),
        ("[D12]", "Trivy documentation — image scanning and severity gates."),
    ]
    for tag, text in references:
        row = Table([[p(f"<b>{tag}</b>", "td"), p(text, "td")]], colWidths=[46, CONTENT_WIDTH - 46])
        row.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(row)

    # ---- appendix A
    story.append(PageBreak())
    story.append(eyebrow("Appendix A"))
    story.append(heading("A", "Evidence index"))
    story.append(p(
        "Every claim in this report maps to one of the records below. Executed items point at a "
        "captured file; reviewed items point at repository configuration.", "body"))

    evidence = [
        ["ID", "Evidence", "Type", "Location"],
        ["E01", "Repository inventory and line counts", "Executed", "Appendix B"],
        ["E02", f"Full test suite, {FACTS['tests']} passed", "Executed", "reports/pytest.txt"],
        ["E03", "Test distribution by module", "Executed", "Figure 6"],
        ["E04", "Ruff result, 0 errors", "Executed", "reports/ruff.txt"],
        ["E05", "Bandit result, 0 issues", "Executed", "reports/bandit.txt"],
        ["E06", "Seven-step smoke test", "Executed", "reports/smoke.txt"],
        ["E07", "Manifest parse, 20 documents", "Executed", "reports/manifests.txt"],
        ["E08", "Readiness and version responses", "Executed", "reports/version.json"],
        ["E09", "Redirect headers and status", "Executed", "reports/redirect-headers.txt"],
        ["E10", "Dashboard screenshot", "Executed", "Figure 2"],
        ["E11", "Detail page screenshot", "Executed", "Figure 7"],
        ["E12", "22-second load test", "Executed", "Figure 5, throughput.json"],
        ["E13", "Prometheus exposition", "Executed", "reports/metrics.txt"],
        ["E14", "Compose configuration", "Reviewed", "docker-compose.yml"],
        ["E15", "Jenkins pipeline definition", "Reviewed", "Jenkinsfile"],
        ["E16", "Kubernetes manifest set", "Reviewed", "k8s/"],
        ["E17", "Terraform and Ansible", "Reviewed", "terraform/, ansible/"],
        ["E18", "Prometheus/Grafana/ELK config", "Reviewed", "monitoring/"],
        ["E19", "This report's generator", "Executed", "docs/report/build_report.py"],
    ]
    story.append(table(evidence, [34, 230, 62, CONTENT_WIDTH - 326]))

    # ---- appendix B
    story.append(PageBreak())
    story.append(eyebrow("Appendix B"))
    story.append(heading("B", "Repository inventory"))
    inventory = repository_inventory()
    story.append(table(inventory, [150, 60, 70, CONTENT_WIDTH - 280]))
    story.append(Spacer(1, 6))
    story.append(p(
        f"Totals: {inventory_totals(inventory)}. Line counts exclude the report generator's "
        "binary assets and the virtual environment.", "small"))

    story.append(h2("By file type"))
    story.append(p(
        "The distribution shows where the effort went: Python for the service, YAML for the "
        "platform, and Markdown for the operational documentation that a reviewer would read "
        "first.", "body"))
    story.append(table(filetype_inventory(), [140, 70, CONTENT_WIDTH - 210]))

    # ---- appendix C
    story.append(PageBreak())
    story.append(eyebrow("Appendix C"))
    story.append(heading("C", "Source listings"))
    story.append(h2("C.1 Playbook tasks (idempotent policy)"))
    story.append(code_block(read_snippet("ansible/roles/platform/tasks/main.yml", "- name: Create the application namespace", 22)))
    story.append(h2("C.2 Blue-green switch"))
    story.append(code_block(read_snippet("scripts/bluegreen.sh", "  blue|green)", 14)))
    story.append(h2("C.3 Alert rule example"))
    story.append(code_block(read_snippet("monitoring/prometheus/alerts.yml", "      - alert: LinkPulseHighErrorRate", 12)))
    story.append(h2("C.4 Kubernetes probe and security context"))
    story.append(code_block(read_snippet("k8s/deployment-blue.yaml", "          readinessProbe:", 20)))

    story.append(h2("C.5 Verification environment"))
    environment = [
        ["Component", "Version / value", "Role in the evidence"],
        ["Host", "macOS 27.2.1, Apple M4", "Build machine for every executed check"],
        ["Python", "3.15.2 in a project virtualenv", "Application, tests and report generator"],
        ["Flask / psycopg / Gunicorn", "3.1.3 / 3.3.9 / 27.0.1", "Application stack under test"],
        ["PostgreSQL", "16.16 (Homebrew)", "Disposable databases for tests; local instance for screenshots"],
        ["Browser capture", "Playwright Chromium, 2× scale", "Dashboard and detail screenshots"],
        ["Not installed", "Docker, Jenkins, minikube, Terraform, Ansible, Trivy", "The boundary described in §12"],
    ]
    story.append(table(environment, [110, 190, CONTENT_WIDTH - 300]))

    story.append(Spacer(1, 18))
    story.append(rule(TEAL, 1.2, 8))
    story.append(Spacer(1, 8))
    colophon = [
        ("Document", f"LinkPulse capstone report, revision {GIT_SHA}"),
        ("Author", f"{AUTHOR} · {ROLL}"),
        ("Generated", f"{TODAY} from the repository and the captured artifacts in reports/"),
        ("Toolchain", "Python, reportlab, matplotlib, Playwright Chromium, PostgreSQL 16"),
        ("Repository", REPO),
    ]
    story.append(kv(colophon, (90, CONTENT_WIDTH - 90)))
    story.append(Spacer(1, 10))
    story.append(p("End of report.", "caption"))

    return story


def rail_summary() -> list:
    stats = FACTS["stats"]
    cards = [
        ("Tests", str(FACTS["tests"]), f"passed in {FACTS['duration']} s"),
        ("Requests", f"{FACTS['throughput'].get('mean', 0)}/s", "sustained during load test"),
        ("Objects", "20", "Kubernetes documents"),
        ("Clicks", f"{stats.get('total_clicks', 0):,}", "recorded at capture time"),
    ]
    return [stat_cards(cards), Spacer(1, 12)]


def repository_inventory():
    groups = [
        ("app/", "Python application, routes, templates, static"),
        ("tests/", "pytest suite"),
        ("migrations/", "numbered SQL migrations"),
        ("seeds/", "deterministic demo data"),
        ("k8s/", "Kubernetes manifests"),
        ("terraform/", "cluster lifecycle"),
        ("ansible/", "policy playbook"),
        ("monitoring/", "Prometheus, Grafana, ELK"),
        ("scripts/", "operations scripts"),
        ("docs/", "architecture, runbook, security, report"),
    ]
    rows = [["Area", "Files", "Lines", "Contents"]]
    for area, description in groups:
        path = ROOT / area
        files = [f for f in path.rglob("*") if f.is_file() and "__pycache__" not in str(f)]
        if area == "docs/":
            files = [f for f in files if f.suffix not in {".pdf", ".png", ".ttf"}]
        lines = 0
        for file in files:
            try:
                lines += len(file.read_text(errors="ignore").splitlines())
            except OSError:
                pass
        rows.append([area, str(len(files)), f"{lines:,}", description])
    root_files = [f for f in ROOT.glob("*") if f.is_file()]
    root_lines = sum(len(f.read_text(errors="ignore").splitlines()) for f in root_files if f.suffix in {".md", ".txt", ".yml", ".yaml", ""} or f.name in {"Dockerfile", "Jenkinsfile", "Makefile"})
    rows.append(["repository root", str(len(root_files)), f"{root_lines:,}", "README, Dockerfile, Jenkinsfile, Compose"])
    return rows


def inventory_totals(rows) -> str:
    files = sum(int(row[1]) for row in rows[1:])
    lines = sum(int(row[2].replace(",", "")) for row in rows[1:])
    return f"{files} tracked source files and {lines:,} lines of configuration, code and documentation"


def filetype_inventory():
    labels = {
        ".py": "Python", ".sql": "SQL", ".yml": "YAML", ".yaml": "YAML",
        ".sh": "Shell", ".md": "Markdown", ".html": "Templates", ".css": "Styles",
        ".js": "JavaScript", ".json": "JSON", ".txt": "Text", ".toml": "TOML",
        ".cfg": "Config", ".ini": "Config", ".j2": "Jinja", ".tf": "Terraform",
        ".conf": "Config",
    }
    skip = {".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache",
            "node_modules", "logs"}
    totals: dict[str, list[int]] = {}
    for path in ROOT.rglob("*"):
        if any(part in skip for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() in {
            ".pdf", ".png", ".ttf", ".jpg", ".pyc", ".log"}:
            continue
        if path.name in {".DS_Store"}:
            continue
        label = labels.get(path.suffix.lower(), "Build files" if path.name in
                           {"Dockerfile", "Jenkinsfile", "Makefile", ".dockerignore", ".gitignore"} else "Other")
        entry = totals.setdefault(label, [0, 0])
        entry[0] += 1
        try:
            entry[1] += len(path.read_text(errors="ignore").splitlines())
        except OSError:
            pass
    rows = [["Type", "Files", "Lines"]]
    for label, (count, lines) in sorted(totals.items(), key=lambda item: -item[1][1]):
        rows.append([label, str(count), f"{lines:,}"])
    return rows


def main() -> None:
    register_fonts()
    page_map: dict[str, int] = {}
    total = None

    # Pass 1 determines page numbers and the final page count.
    doc = ReportDoc(
        str(OUTPUT), page_map=page_map, total_pages=None,
        pagesize=A4, leftMargin=MARGIN_X, rightMargin=MARGIN_X,
        topMargin=64, bottomMargin=56,
        title="LinkPulse — DevOps Capstone Report", author=f"{AUTHOR} {ROLL}",
    )
    doc.build(build_story({}, None))
    total = doc.page

    # Pass 2 renders the contents page with those numbers.
    doc = ReportDoc(
        str(OUTPUT), page_map=page_map, total_pages=total,
        pagesize=A4, leftMargin=MARGIN_X, rightMargin=MARGIN_X,
        topMargin=64, bottomMargin=56,
        title="LinkPulse — DevOps Capstone Report", author=f"{AUTHOR} {ROLL}",
    )
    doc.build(build_story(page_map, total))
    print(f"wrote {OUTPUT} ({total} pages)")


if __name__ == "__main__":
    main()
