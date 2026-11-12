"""Render the continual-learning harness figures used by the master Word guide.

Figures are drawn from the repository's code and docs as checked on 2026-11-12.
Status labels on each figure match the status table in the guide.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures" / "continual-learning"
W = 1600
BG = "#F8FAFC"
SCRATCH = ImageDraw.Draw(Image.new("RGB", (4, 4)))

INK = "#0F2440"
BODY = "#1F2937"
MUTED = "#475569"
LINE = "#334155"
RED = "#B91C1C"
GREEN = "#15803D"
AMBER = "#B45309"

STYLE = {
    "run": ("#EFF6FF", "#1D4ED8"),
    "learn": ("#ECFDF5", "#059669"),
    "hitl": ("#F3E8FF", "#7C3AED"),
    "store": ("#FFFFFF", "#475569"),
    "pin": ("#FEF9C3", "#CA8A04"),
    "gate": ("#FFF7ED", "#EA580C"),
    "plan": ("#FFFBEB", "#B45309"),
    "warn": ("#FEF2F2", "#DC2626"),
    "dev": ("#F5F5F4", "#78716C"),
    "done": ("#F0FDF4", "#15803D"),
}

REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_FONTS: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(BOLD if bold else REG, size)
    return _FONTS[key]


def wrap(text: str, f: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            cand = f"{cur} {word}".strip()
            if SCRATCH.textlength(cand, font=f) <= max_w:
                cur = cand
            else:
                if cur:
                    lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def cx(self) -> int:
        return self.x + self.w // 2

    @property
    def cy(self) -> int:
        return self.y + self.h // 2

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h


class Fig:
    def __init__(self, title: str, subtitle: str, height: int = 2600) -> None:
        self.img = Image.new("RGB", (W, height), BG)
        self.d = ImageDraw.Draw(self.img)
        self.d.text((40, 30), title, fill=INK, font=font(34, True))
        lines = wrap(subtitle, font(24), W - 80)
        for i, line in enumerate(lines):
            self.d.text((40, 80 + i * 32), line, fill=MUTED, font=font(24))
        self.max_y = 80 + 32 * len(lines)
        self.top = self.max_y + 60

    def text_bg(self, x: int, y: int, text: str, color: str, size: int = 20) -> None:
        f = font(size, True)
        bbox = self.d.textbbox((x, y), text, font=f)
        self.d.rectangle((bbox[0] - 4, bbox[1] - 2, bbox[2] + 4, bbox[3] + 2), fill=BG)
        self.d.text((x, y), text, fill=color, font=f)
        self.max_y = max(self.max_y, bbox[3] + 4)

    def section(self, x: int, y: int, text: str, color: str = INK) -> None:
        self.d.text((x, y), text, fill=color, font=font(24, True))
        self.max_y = max(self.max_y, y + 30)

    def tag(self, x: int, y: int, text: str, color: str) -> None:
        f = font(19, True)
        tw = int(SCRATCH.textlength(text, font=f))
        self.d.rounded_rectangle((x, y, x + tw + 16, y + 28), radius=6, fill=color)
        self.d.text((x + 8, y + 3), text, fill="#FFFFFF", font=f)

    def box(self, x: int, y: int, w: int, title: str, body: str = "",
            style: str = "store", tag: str | None = None, tag_color: str = INK,
            dashed: bool = False) -> Rect:
        pad = 18
        tf, bf = font(27, True), font(22)
        t_lines = wrap(title, tf, w - 2 * pad)
        b_lines = wrap(body, bf, w - 2 * pad) if body else []
        h = pad + len(t_lines) * 34 + (10 if b_lines else 0) + len(b_lines) * 28 + pad
        fill, outline = STYLE[style]
        if tag:
            self.tag(x, y - 34, tag, tag_color)
        self.d.rounded_rectangle((x, y, x + w, y + h), radius=12, fill=fill)
        if dashed:
            self.dashed_rect(x, y, x + w, y + h, outline, width=3)
        else:
            self.d.rounded_rectangle((x, y, x + w, y + h), radius=12, outline=outline, width=3)
        ty = y + pad
        for line in t_lines:
            self.d.text((x + pad, ty), line, fill=INK, font=tf)
            ty += 34
        if b_lines:
            ty += 10
            for line in b_lines:
                self.d.text((x + pad, ty), line, fill=BODY, font=bf)
                ty += 28
        rect = Rect(x, y, w, h)
        self.max_y = max(self.max_y, rect.bottom)
        return rect

    def dashed_rect(self, x0: int, y0: int, x1: int, y1: int, color: str, width: int = 3) -> None:
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.dashed_line(a, b, color, width)

    def dashed_line(self, p0: tuple[float, float], p1: tuple[float, float], color: str, width: int = 3) -> None:
        x0, y0 = p0
        x1, y1 = p1
        length = math.hypot(x1 - x0, y1 - y0)
        if length == 0:
            return
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        pos = 0.0
        on = True
        while pos < length:
            step = min(12 if on else 9, length - pos)
            if on:
                self.d.line(
                    [(x0 + ux * pos, y0 + uy * pos), (x0 + ux * (pos + step), y0 + uy * (pos + step))],
                    fill=color, width=width,
                )
            pos += step
            on = not on

    def arrow(self, p0: tuple[int, int], p1: tuple[int, int], color: str = LINE, dashed: bool = False) -> None:
        if dashed:
            self.dashed_line(p0, p1, color, 3)
        else:
            self.d.line([p0, p1], fill=color, width=3)
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        head, spread = 18, 0.42
        pts = [
            p1,
            (p1[0] - head * math.cos(ang - spread), p1[1] - head * math.sin(ang - spread)),
            (p1[0] - head * math.cos(ang + spread), p1[1] - head * math.sin(ang + spread)),
        ]
        self.d.polygon(pts, fill=color)

    def polyline(self, points: list[tuple[int, int]], color: str = LINE) -> None:
        self.d.line(points, fill=color, width=3)
        self.arrow(points[-2], points[-1], color=color)

    def note(self, x: int, y: int, w: int, text: str, color: str = MUTED, size: int = 22) -> None:
        f = font(size)
        lines = wrap(text, f, w)
        for i, line in enumerate(lines):
            self.d.text((x, y + i * (size + 8)), line, fill=color, font=f)
        self.max_y = max(self.max_y, y + len(lines) * (size + 8))

    def save(self, name: str) -> Path:
        OUT.mkdir(parents=True, exist_ok=True)
        cropped = self.img.crop((0, 0, W, min(self.img.height, self.max_y + 40)))
        out = OUT / name
        cropped.save(out, format="PNG", optimize=True)
        return out


def figure_system_context() -> Path:
    f = Fig("Figure 1 · System and agent context",
            "What runs the harness, what holds state, and which parts are development process only. "
            "Status labels show what the repository implements today.")
    y1 = f.top
    a = f.box(40, y1 + 34, 370, "Operators and reviewers",
              "Studio playground at /playground and review surface at /review/packages/{run_id}. Bearer JWT required.",
              "run", "IMPLEMENTED", INK)
    b = f.box(440, y1 + 34, 370, "Administrators",
              "Adjudication, labels, datasets, releases, approvals, transitions, tripwires, learning freeze.",
              "run", "IMPLEMENTED", INK)
    c = f.box(840, y1 + 34, 370, "Development agents",
              "Cursor, Codex and VS Code change the repo through reviewed branches and PRs. Not part of the runtime.",
              "dev", "DEVELOPMENT PROCESS", MUTED, dashed=True)
    d = f.box(1240, y1 + 34, 320, "Client systems",
              "Upload through the API with an Idempotency-Key header.", "run", "IMPLEMENTED", INK)

    y2 = max(a.bottom, b.bottom, c.bottom, d.bottom) + 90
    e = f.box(40, y2, 520, "FastAPI service",
              "OIDC JWT validation (HS256 test mode locally). Tenant, roles, consent and permissions come only from token claims.",
              "run", "IMPLEMENTED", INK)
    g = f.box(600, y2, 500, "Governance API",
              "/v1/learning-candidates, /v1/datasets, /v1/releases with evaluations, approval, transitions, route, tripwires; /v1/learning-freeze.",
              "learn", "IMPLEMENTED", GREEN)
    h = f.box(1140, y2, 420, "Audit and operations",
              "/metrics, /v1/audit/export (hash-chained NDJSON), recovery report.", "store", "IMPLEMENTED", INK)

    f.arrow((a.cx, a.bottom), (e.cx - 80, e.y))
    f.arrow((b.cx, b.bottom), (g.cx - 60, g.y))
    f.arrow((d.cx, d.bottom), (h.cx + 60, h.y), dashed=True)

    y3 = max(e.bottom, g.bottom, h.bottom) + 90
    p = f.box(40, y3, 600, "PostgreSQL 17",
              "Packages, runs, execution events, outbox, leases, field occurrences and decisions, labels, dataset snapshots, candidates, releases, routing decisions, tripwires, LangGraph checkpoints.",
              "store", "IMPLEMENTED", INK)
    wkr = f.box(700, y3, 420, "Worker (LangGraph)",
                "Durable package graph: parse, classify, extract, verify, review interrupt, rollup. Reads pinned snapshots.",
                "run", "IMPLEMENTED", INK)
    art = f.box(1180, y3, 380, "Artifact store",
                "Filesystem objects addressed by SHA-256: pages, parse artifacts, outputs.", "store", "IMPLEMENTED", INK)

    f.arrow((e.cx - 80, e.bottom), (p.cx + 40, p.y))
    f.arrow((g.cx - 100, g.bottom), (p.right - 40, p.y))
    f.arrow((p.right, p.cy), (wkr.x, wkr.cy))
    f.arrow((wkr.right, wkr.cy), (art.x, art.cy))

    y4 = max(p.bottom, wkr.bottom, art.bottom) + 90
    k = f.box(40, y4, 600, "Registry pins",
              "Element SKILL.md files (8 v1), Trade Finance type SKILL.md files (6 v1), type cells, retry and routing profiles. Snapshot digests are recorded per run.",
              "pin", "IMPLEMENTED", AMBER)
    m = f.box(700, y4, 420, "ModelGateway",
              "Fixture provider by default. Ollama on loopback for evaluation only. Idempotency record per model call.",
              "store", "IMPLEMENTED", INK)
    o = f.box(1180, y4, 380, "Tenant overlays",
              "Markers and regex patterns from approved tenant type onboarding, stored in tenant_learning_overlays and loaded by the worker.",
              "pin", "IMPLEMENTED", AMBER)

    f.arrow((k.right - 60, k.y), (wkr.x + 40, wkr.bottom))
    f.arrow((m.cx, m.y), (wkr.cx, wkr.bottom))
    f.arrow((o.x + 60, o.y), (wkr.right - 40, wkr.bottom), color=GREEN)

    y5 = max(k.bottom, m.bottom, o.bottom) + 70
    f.note(40, y5, 1520,
           "Not part of the runtime: development agents. Their process is in docs/multi-editor-development.md and "
           "docs/model-reasoning-allocation.md. The IDE skills under ~/.cursor/skills-cursor are tooling and are not "
           "used by the IDP worker.", MUTED, 22)
    return f.save("01-system-context.png")


def figure_governed_loop() -> Path:
    f = Fig("Figure 2 · Governed learning loop: runtime plane and learning plane",
            "Corrections are captured immediately. Today they reach the runtime only through approved tenant onboarding "
            "overlays. Release states gate records; they do not change the worker.")
    cols = [40, 440, 840, 1240]
    cw = [360, 360, 360, 320]

    band = f.top
    f.section(40, band, "LEARNING OUTPUTS THAT REACH THE RUNTIME", INK)
    ov = f.box(cols[0], band + 70, cw[0], "Tenant overlays",
               "Approved tenant type onboarding writes markers and patterns to tenant_learning_overlays.",
               "pin", "IMPLEMENTED", AMBER)
    pins = f.box(cols[1], band + 70, cw[1], "Pinned runtime artifacts",
                 "Skill files, cells and type packs as pinned. Candidates and releases do not change them.",
                 "pin", "NO AUTOMATIC INSTALL", RED, dashed=True)
    gap = f.box(cols[2], band + 70, 720, "Not reaching the runtime",
                "Evidence, labels, dataset snapshots, candidates, pattern proposals, release states and routing decisions have no reader in the worker. Learning freeze has no runtime effect.",
                "warn", "GAP", RED)

    lane1 = max(ov.bottom, pins.bottom, gap.bottom) + 110
    f.section(40, lane1, "RUNTIME PLANE", INK)
    r = [
        f.box(cols[0], lane1 + 70, cw[0], "Intake and parse",
              "Automatic intake or contract binding. Docling adapter writes a canonical parse artifact.",
              "run", "IMPLEMENTED", INK),
        f.box(cols[1], lane1 + 70, cw[1], "Classify, extract, verify",
              "Pinned skills, cells and type pack. Deterministic checks decide. A model may only propose values.",
              "run", "IMPLEMENTED", INK),
        f.box(cols[2], lane1 + 70, cw[2], "Review gate",
              "The thread parks in Postgres until a reviewer decides. Corrections are append-only.",
              "hitl", "IMPLEMENTED", "#6D28D9"),
        f.box(cols[3], lane1 + 70, cw[3], "Rollup and delivery",
              "Document and package status. Execution events are never rewritten.",
              "run", "IMPLEMENTED", INK),
    ]
    for p, q in zip(r, r[1:]):
        f.arrow((p.right, p.cy), (q.x, q.cy))

    lane2 = max(x.bottom for x in r) + 110
    f.section(40, lane2, "LEARNING PLANE", GREEN)
    row_a = lane2 + 70
    la = [
        f.box(cols[0], row_a, cw[0], "1 · Learning evidence",
              "Correction or adjudication event with consent state, permission scope and provenance.",
              "learn", "IMPLEMENTED", GREEN),
        f.box(cols[1], row_a, cw[1], "2 · GOLD or REVIEWED",
              "Admin assigns the quality tier. Only a CORRECT decision with GOLD or REVIEWED becomes a label.",
              "learn", "IMPLEMENTED", GREEN),
        f.box(cols[2], row_a, cw[2], "3 · Immutable label",
              "Stores the corrected value and lineage: run, occurrence, adjudication, evidence regions.",
              "learn", "IMPLEMENTED", GREEN),
        f.box(cols[3], row_a, cw[3], "4 · Dataset snapshot",
              "Training or held-out set. SHA-256 over sorted label IDs. Changes create a new dataset ID.",
              "learn", "IMPLEMENTED", GREEN),
    ]
    for p, q in zip(la, la[1:]):
        f.arrow((p.right, p.cy), (q.x, q.cy))
    mid1 = r[2].bottom + 60
    f.polyline([(r[2].cx, r[2].bottom), (r[2].cx, mid1), (340, mid1), (340, la[0].y)])

    row_b = max(x.bottom for x in la) + 110
    lb = [
        f.box(cols[0], row_b, cw[0], "5 · Learning candidate",
              "Draft only. Needs GOLD evidence, training consent and candidate_generation permission.",
              "learn", "IMPLEMENTED", GREEN),
        f.box(cols[1], row_b, cw[1], "6 · Held-out evaluation",
              "Judged server-side as PASS, FAIL or INCONCLUSIVE. A critical escape fails the gate.",
              "gate", "IMPLEMENTED", "#C2410C"),
        f.box(cols[2], row_b, cw[2], "7 · Independent approval",
              "Approver differs from creator. Learning freeze must be off. Locks a snapshot digest.",
              "gate", "IMPLEMENTED", "#C2410C"),
        f.box(cols[3], row_b, cw[3], "8 · Shadow, canary, active",
              "Records routing decisions. Shadow has no authority. Canary is bounded at 0–25%.",
              "gate", "RECORDS ONLY", RED),
    ]
    mid2 = la[3].bottom + 55
    f.polyline([(la[3].cx, la[3].bottom), (la[3].cx, mid2), (340, mid2), (340, lb[0].y)])
    for p, q in zip(lb, lb[1:]):
        f.arrow((p.right, p.cy), (q.x, q.cy))

    f.note(40, max(x.bottom for x in lb) + 60, 1520,
           "Red and amber boxes are where the gap sits. Evidence, labels, datasets, candidates and evaluations are implemented. "
           "The step from ACTIVE to a changed worker output is not implemented in the repository, and the only runtime-facing "
           "output today is tenant onboarding overlays.", RED, 22)
    return f.save("02-governed-learning-loop.png")


def figure_sequence() -> Path:
    f = Fig("Figure 3 · One document through the harness",
            "Sequence for one package, then a reviewer correction and the governed steps that follow. Numbers show the order of events.")
    lanes = [
        ("Operator", "Operator / reviewer"),
        ("Administrator", "Administrator"),
        ("API", "API"),
        ("PostgreSQL", "PostgreSQL"),
        ("Worker", "Worker (LangGraph)"),
        ("Registry", "Registry + ModelGateway"),
    ]
    top = f.top
    xs: dict[str, int] = {}
    for i, (key, title) in enumerate(lanes):
        cx = 200 + i * 250
        xs[key] = cx
        f.box(cx - 100, top, 200, title, "", "store", None)
    life_top = top + 110
    life_bottom = top + 1000
    for cx in xs.values():
        f.d.line([(cx, life_top), (cx, life_bottom)], fill="#94A3B8", width=2)

    def msg(y: int, a: str, b: str, text: str, dashed: bool = False, color: str = LINE) -> None:
        f.arrow((xs[a], y), (xs[b], y), color=color, dashed=dashed)
        mid = (xs[a] + xs[b]) // 2
        f.text_bg(mid - int(SCRATCH.textlength(text, font=font(20, True))) // 2, y - 30, text, color)

    steps = [
        (290, "Operator", "API", "1 · POST upload with Idempotency-Key", False, LINE),
        (350, "API", "PostgreSQL", "2 · package and outbox event, one transaction", False, LINE),
        (410, "Worker", "PostgreSQL", "3 · lease run, load checkpoint", False, LINE),
        (470, "Worker", "Registry", "4 · load pinned skill, cell and type snapshot", False, LINE),
        (530, "Worker", "Registry", "5 · model call (fixture by default)", True, LINE),
        (590, "Worker", "PostgreSQL", "6 · stages, artifacts, events, review interrupt", False, LINE),
        (670, "Operator", "API", "7 · POST field review: CORRECT with reason and evidence", False, LINE),
        (730, "API", "PostgreSQL", "8 · append field decision (never overwritten)", False, LINE),
        (810, "Administrator", "API", "9 · adjudicate: GOLD, REVIEWED, WEAK, EXCLUDED, CONFLICTED", False, LINE),
        (870, "API", "PostgreSQL", "10 · mint immutable label; create dataset snapshot", False, LINE),
        (950, "Administrator", "API", "11 · POST candidate, release, evaluation, approval", False, LINE),
        (1010, "API", "PostgreSQL", "12 · release state and routing decisions appended", False, LINE),
        (1090, "Worker", "Registry", "13 · pins read; release state not read", True, RED),
    ]
    for y, a, b, text, dashed, color in steps:
        msg(y, a, b, text, dashed, color)

    f.box(40, life_bottom + 60, 1520, "Reading the sequence",
          "Steps 1–6 are the runtime plane. Steps 7–12 are the learning plane. Step 13 is the gap: the worker does not read release "
          "state. Tenant overlays from approved onboarding are the one learning output the worker loads today.",
          "warn", "NOTE", RED)
    return f.save("03-document-sequence.png")


def figure_dataset_augmentation() -> Path:
    f = Fig("Figure 4 · Golden baseline and append-only dataset augmentation",
            "Static golden fixtures stay separate. New labels enter through adjudication and create new dataset snapshots. "
            "Existing releases keep the dataset IDs they pinned.")
    y = f.top + 34
    g = f.box(40, y, 300, "Golden baseline",
              "fixtures/ and pack fixtures, scored by idp fixture-score. Not edited to pass a test.",
              "pin", "IMPLEMENTED", AMBER)
    c = f.box(380, y, 290, "1 · Reviewer correction",
              "CORRECT with a controlled reason code and evidence box. Original value kept.",
              "hitl", "IMPLEMENTED", "#6D28D9")
    a = f.box(710, y, 270, "2 · Adjudication",
              "GOLD, REVIEWED, WEAK, EXCLUDED or CONFLICTED. Admin only.",
              "learn", "IMPLEMENTED", GREEN)
    l = f.box(1020, y, 260, "3 · Learning label",
              "Only CORRECT with GOLD or REVIEWED. Keeps lineage. Immutable.",
              "learn", "IMPLEMENTED", GREEN)
    d = f.box(1320, y, 240, "4 · Dataset snapshot",
              "New dataset ID per change. SHA-256 of sorted label IDs.",
              "learn", "IMPLEMENTED", GREEN)
    f.arrow((c.right, c.cy), (a.x, a.cy))
    f.arrow((a.right, a.cy), (l.x, l.cy))
    f.arrow((l.right, l.cy), (d.x, d.cy))

    y2 = max(x.bottom for x in (g, c, a, l, d)) + 130
    r = f.box(380, y2, 500, "5 · Release creation gate",
              "Training and held-out sets must not share a label ID (409 if they do). Training consent required. Tenant-scoped.",
              "gate", "IMPLEMENTED", "#C2410C")
    f.arrow((d.cx, d.bottom), (r.right, r.cy))

    y3 = r.bottom + 130
    f.section(40, y3 - 70, "EVALUATION SETS (docs/learning-loop.md)")
    s1 = f.box(40, y3, 290, "Training set", "Visible to pattern and candidate miners.", "learn", "IMPLEMENTED", GREEN)
    s2 = f.box(360, y3, 300, "Sealed held-out set",
               "Suite ID must start with held-out:. Judged server-side.", "gate", "IMPLEMENTED", "#C2410C")
    s3 = f.box(690, y3, 280, "Regression bank", "Guards previously fixed layouts.", "plan", "PLANNED", AMBER)
    s4 = f.box(1000, y3, 290, "Blind production audit", "Sampled traffic for drift and safety.", "plan", "PLANNED", AMBER)
    s5 = f.box(1320, y3, 240, "Challenge sets", "Adversarial and low-legibility cases.", "plan", "PLANNED", AMBER)
    f.arrow((640, r.bottom), (s2.right - 40, s2.y))

    f.note(40, max(x.bottom for x in (s1, s2, s3, s4, s5)) + 60, 1520,
           "Augmenting a set means posting a new dataset with more label IDs. The old dataset ID and its pinned digest stay "
           "unchanged, so a release that pinned the old set keeps the old set. A later INVALID_PIN check recomputes the digests "
           "and demotes a release whose pinned state no longer matches.", BODY, 22)
    return f.save("04-dataset-augmentation.png")


def figure_promotion() -> Path:
    f = Fig("Figure 5 · Release lifecycle, shadow and canary, demotion and freeze",
            "Transitions follow the TRANSITIONS table in release_repository.py. Serving states record decisions; no code path "
            "changes runtime output from these states.")
    y = f.top + 34
    names = [
        ("DRAFT", "Release snapshot created. Pins candidate, datasets and runtime config.", "run"),
        ("EVALUATED", "Held-out evaluation PASS, recorded through the evaluation endpoint.", "gate"),
        ("APPROVED", "Admin other than the creator approves. Snapshot digest locked.", "gate"),
        ("SHADOW", "Decisions recorded. served = false, authority = NONE.", "gate"),
        ("CANARY", "Served only when a hash bucket is below the canary percent (cap 25).", "gate"),
        ("ACTIVE", "Serving record. Does not change worker output today.", "gate"),
    ]
    st: dict[str, Rect] = {}
    x = 40
    for name, body, style in names:
        st[name] = f.box(x, y, 205, name, body, style, None)
        x += 262
    row2 = max(b.bottom for b in st.values()) + 120
    st["INCONCLUSIVE"] = f.box(40, row2, 300, "INCONCLUSIVE",
                               "Evaluation FAIL or not enough evidence. Re-evaluation allowed.", "plan", None)
    st["ROLLED_BACK"] = f.box(700, row2, 300, "ROLLED_BACK",
                              "Explicit admin rollback from APPROVED, SHADOW, CANARY or ACTIVE. Terminal.", "warn", None)
    st["DEMOTED"] = f.box(1300, row2, 260, "DEMOTED",
                          "Tripwire or INVALID_PIN from a live state. Terminal.", "warn", None)

    def ctr(a: str, b: str, color: str = LINE) -> None:
        f.arrow((st[a].right, st[a].cy), (st[b].x, st[b].cy), color=color)

    for a, b in [("DRAFT", "EVALUATED"), ("EVALUATED", "APPROVED"), ("APPROVED", "SHADOW"),
                 ("SHADOW", "CANARY"), ("CANARY", "ACTIVE")]:
        ctr(a, b)
    f.arrow((st["DRAFT"].cx, st["DRAFT"].bottom), (st["INCONCLUSIVE"].cx, st["INCONCLUSIVE"].y))
    f.arrow((st["INCONCLUSIVE"].right - 40, st["INCONCLUSIVE"].y), (st["EVALUATED"].cx - 40, st["EVALUATED"].bottom), color=AMBER)
    f.arrow((st["APPROVED"].cx, st["APPROVED"].bottom), (st["ROLLED_BACK"].cx - 80, st["ROLLED_BACK"].y), color=RED)
    f.arrow((st["ACTIVE"].cx, st["ACTIVE"].bottom), (st["DEMOTED"].cx, st["DEMOTED"].y), color=RED)

    y3 = max(b.bottom for b in st.values()) + 90
    left = f.box(40, y3, 760, "Demotion and tripwires",
                 "INVALID_PIN fires automatically on a route call when the recomputed snapshot digest differs from the approved one. "
                 "Six other reason codes are posted to /tripwires and demote a live release. The repo does not detect them automatically: "
                 "CUSTODY_FAILURE, PROVENANCE_FAILURE, CRITICAL_ESCAPE, IMMUTABLE_RULE_VIOLATION, SAFETY_REGRESSION, OPERATIONAL_DEGRADATION.",
                 "warn", "DEMOTION", RED)
    f.box(840, y3, 720, "Learning freeze",
          "POST /v1/learning-freeze with FREEZE blocks approvals and serving transitions. Canary decisions become served = false. "
          "Approved pins are not removed.",
          "warn", "FREEZE", RED)
    return f.save("05-release-lifecycle-and-demotion.png")


def figure_eval_loop() -> Path:
    f = Fig("Figure 6 · Closed-loop evaluation on the laptop (synthetic corpus)",
            "scripts/run_continual_learning_eval.py runs the loop on samples/continual_learning. Overlays live in process; "
            "the script does not write them to the database.")
    y = f.top + 34
    a = f.box(40, y, 270, "0 · Baseline", "Score held-out documents with the starting markers and regex.", "store", "MEASURED", INK)
    b = f.box(340, y, 270, "1 · Capture train errors", "Misclassified headings and missed field values become corrections.", "hitl", "MEASURED", "#6D28D9")
    c = f.box(640, y, 270, "2 · Mine", "15 type markers and 10 field patterns mined in iteration 1.", "learn", "MEASURED", GREEN)
    d = f.box(940, y, 270, "3 · Activate overlays", "Tenant-scoped overlay registry. Not written to the database.", "pin", "MEASURED", AMBER)
    e = f.box(1240, y, 320, "4 · Re-score held-out", "Iterations 1 and 2 re-score the 16 held-out documents.", "gate", "MEASURED", "#C2410C")
    for p, q in ((a, b), (b, c), (c, d), (d, e)):
        f.arrow((p.right, p.cy), (q.x, q.cy))

    y2 = max(x.bottom for x in (a, b, c, d, e)) + 130
    f.section(40, y2 - 70, "MEASURED RESULT (run on 2026-11-12, exit code 0)")
    f.box(40, y2, 740, "Document type accuracy",
          "Iteration 0: 0% (0 of 16 held-out documents)  →  Iteration 1: 100%  →  Iteration 2: 100%",
          "done", "IMPLEMENTED", GREEN)
    f.box(820, y2, 740, "Element field accuracy",
          "Iteration 0: 9.1% (4 of 44 fields)  →  Iteration 1: 100%  →  Iteration 2: 100%",
          "done", "IMPLEMENTED", GREEN)
    f.note(40, y2 + 190, 1520,
           "Scope: 32 synthetic documents in samples/continual_learning (16 train, 16 held-out). Layouts are shared across the two splits and only "
           "values change. Headings sit outside the starting markers by design, so the baseline is weak on purpose. This shows the loop mechanics "
           "work. It is not evidence about production accuracy. Iteration 2 mines nothing new.",
           MUTED, 22)
    return f.save("06-eval-harness-loop.png")


def main() -> None:
    for p in (
        figure_system_context(),
        figure_governed_loop(),
        figure_sequence(),
        figure_dataset_augmentation(),
        figure_promotion(),
        figure_eval_loop(),
    ):
        print(p)


if __name__ == "__main__":
    main()
