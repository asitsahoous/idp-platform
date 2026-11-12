"""Build the IDP Continual Learning Harness Word document (.docx) with embedded diagrams and links."""
from __future__ import annotations

import base64
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = Path("/tmp/cl_figs")
FIG_DIR.mkdir(parents=True, exist_ok=True)

DRIVE_DOWNLOADS = {
    "continual_learning_loop.png": "/home/ubuntu/.cursor/projects/workspace/agent-tools/03961c70-cd86-41af-9b9a-7fd3220caf8b.txt",
    "knowledge_matrix.png": "/home/ubuntu/.cursor/projects/workspace/agent-tools/e6268d29-7969-4538-95e7-947e2f7a1c2e.txt",
    "state_and_memory.png": "/home/ubuntu/.cursor/projects/workspace/agent-tools/563fa44a-53b6-411b-ad3d-6c0806c50335.txt",
    "walkthrough_governance.png": "/home/ubuntu/.cursor/projects/workspace/agent-tools/67f021d0-8983-446d-b0c9-a7cd86ac3318.txt",
    "walkthrough_failure.png": "/home/ubuntu/.cursor/projects/workspace/agent-tools/5e4d5a30-fa6c-4efa-841a-2f4032a16145.txt",
    "package_graph.png": "/home/ubuntu/.cursor/projects/workspace/agent-tools/932237c0-eaf1-4085-864c-855e0bbd4b41.txt",
    "harness_data_flow.png": "/home/ubuntu/.cursor/projects/workspace/agent-tools/c0bc858e-fe7a-4719-bb6a-3068de27d0c2.txt",
}


def decode_drive_figures() -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for name, src in DRIVE_DOWNLOADS.items():
        p = Path(src)
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            raw = FIG_DIR / f"raw_{name}"
            raw.write_bytes(base64.b64decode(data["base64"]))
            im = Image.open(raw).convert("RGB")
            if im.width > 1250:
                ratio = 1250 / im.width
                im = im.resize((1250, int(im.height * ratio)), Image.Resampling.LANCZOS)
            out = FIG_DIR / name
            im.quantize(colors=64, method=Image.Quantize.FASTOCTREE).save(out, format="PNG", optimize=True)
            paths[name] = out
    return paths


def _font(size: int = 16, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size=size)
    return ImageFont.load_default()


def _box(draw: ImageDraw.ImageDraw, xy: tuple[int, int, int, int], title: str, lines: list[str], fill: str, outline: str) -> None:
    draw.rounded_rectangle(xy, radius=10, fill=fill, outline=outline, width=3)
    x0, y0, x1, _ = xy
    draw.text((x0 + 14, y0 + 10), title, fill="#0F2440", font=_font(16, bold=True))
    y = y0 + 34
    for line in lines:
        draw.text((x0 + 14, y), line, fill="#1F2937", font=_font(13, bold=False))
        y += 19


def _arrow(draw: ImageDraw.ImageDraw, p0: tuple[int, int], p1: tuple[int, int], color: str = "#174A7E", label: str = "") -> None:
    draw.line([p0, p1], fill=color, width=3)
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    if abs(dx) >= abs(dy):
        sign = 1 if dx >= 0 else -1
        pts = [p1, (p1[0] - 10 * sign, p1[1] - 6), (p1[0] - 10 * sign, p1[1] + 6)]
    else:
        sign = 1 if dy >= 0 else -1
        pts = [p1, (p1[0] - 6, p1[1] - 10 * sign), (p1[0] + 6, p1[1] - 10 * sign)]
    draw.polygon(pts, fill=color)
    if label:
        mx = (p0[0] + p1[0]) // 2
        my = (p0[1] + p1[1]) // 2 - 16
        draw.text((mx - 30, my), label, fill=color, font=_font(12, bold=True))


def draw_promotion_demotion_diagram() -> Path:
    img = Image.new("RGB", (1500, 820), "#F8FAFC")
    d = ImageDraw.Draw(img)
    d.text((30, 20), "Candidate Promotion, Shadow/Canary Rollout & Automatic Tripwire Demotion (M5.4 / M5.5)", fill="#0F2440", font=_font(22, bold=True))
    d.text((30, 52), "Source: src/idp_platform/storage/release_repository.py & src/idp_platform/api/promotion.py", fill="#475569", font=_font(14))

    _box(d, (30, 100, 260, 230), "1. DRAFT Release", [
        "POST /v1/releases",
        "Pins candidate_sha256,",
        "training_dataset_id,",
        "heldout_dataset_id (disjoint),",
        "training consent verified",
    ], "#EFF6FF", "#1D4ED8")

    _box(d, (310, 100, 590, 230), "2. Held-Out Gate", [
        "POST /v1/releases/{id}/evaluations",
        "• Zero critical_escape (VETO)",
        "• downstream_decision_correct",
        "• Stratum >= 3 labels/doc type",
        "• Model ECE <= 0.10 (if LLM)",
    ], "#FEF3C7", "#D97706")

    _box(d, (310, 270, 590, 365), "INCONCLUSIVE State", [
        "If stratum < min or metrics",
        "incomplete: incumbent stays",
        "active; can re-evaluate later",
    ], "#FFFBEB", "#B45309")

    _box(d, (640, 100, 910, 230), "3. EVALUATED -> APPROVED", [
        "POST /v1/releases/{id}/approval",
        "• Independent admin required",
        "  (approver != created_by)",
        "• Learning freeze must be OFF",
        "• Locks snapshot_sha256",
    ], "#ECFDF5", "#059669")

    _box(d, (960, 100, 1210, 230), "4. SHADOW Mode", [
        "Transition -> SHADOW",
        "POST /v1/releases/{id}/route",
        "• Evaluates side-by-side",
        "• served = False",
        "• authority = NONE (0%)",
    ], "#F3E8FF", "#7C3AED")

    _box(d, (1240, 100, 1470, 230), "5. CANARY -> ACTIVE", [
        "Transition -> CANARY / ACTIVE",
        "• Deterministic SHA-256 bucket",
        "• Bounded 1-25% canary cap",
        "• authority = BOUNDED",
        "• Re-verifies snapshot_sha256",
    ], "#DCFCE7", "#15803D")

    _arrow(d, (260, 165), (310, 165), "#1D4ED8", "eval")
    _arrow(d, (450, 230), (450, 270), "#B45309", "min stratum")
    _arrow(d, (590, 165), (640, 165), "#059669", "PASS")
    _arrow(d, (910, 165), (960, 165), "#7C3AED", "dual-admin")
    _arrow(d, (1210, 165), (1240, 165), "#15803D", "promote")

    _box(d, (30, 430, 720, 770), "Automatic Demotion Tripwires -> Terminal DEMOTED State", [
        "POST /v1/releases/{id}/tripwires  OR  auto-triggered during /route:",
        "1. CUSTODY_FAILURE — artifact or evidence custody chain broken",
        "2. PROVENANCE_FAILURE — missing lineage link from package -> label -> candidate",
        "3. INVALID_PIN — snapshot_sha256 mismatch (e.g. out-of-band evaluation/dataset change)",
        "4. CRITICAL_ESCAPE — high-consequence error slipped past verification",
        "5. IMMUTABLE_RULE_VIOLATION — deterministic domain/contract rule breached",
        "6. SAFETY_REGRESSION — statistically supported regression on audit/canary traffic",
        "7. OPERATIONAL_DEGRADATION — latency/error budget breach",
        "Effect: Immediately sets state = DEMOTED (irreversible), authority = NONE, logs to ledger.",
    ], "#FEF2F2", "#DC2626")

    _box(d, (770, 430, 1470, 770), "Explicit Rollback & Tenant Learning Freeze Controls", [
        "Explicit Rollback (Transition -> ROLLED_BACK):",
        "• Admin calls POST /v1/releases/{id}/transitions with to_state='ROLLED_BACK'",
        "• Allowed from APPROVED, SHADOW, CANARY, or ACTIVE",
        "• Terminal state for that release snapshot; incumbent pin continues serving",
        "",
        "Platform / Tenant Learning Freeze (POST /v1/learning-freeze):",
        "• Action: FREEZE or UNFREEZE (advisory lock per tenant)",
        "• Blocks all new approvals and blocks SHADOW/CANARY/ACTIVE transitions",
        "• Forces CANARY routing decisions to served=False, authority=NONE immediately",
        "• Already-approved baseline runtime pins continue serving safely",
    ], "#EFF6FF", "#1E40AF")

    _arrow(d, (1085, 230), (500, 430), "#DC2626", "Tripwire -> DEMOTED")
    _arrow(d, (1355, 230), (1050, 430), "#1E40AF", "Rollback / Freeze")

    out = FIG_DIR / "custom_promotion_demotion_state_machine.png"
    img.quantize(colors=48, method=Image.Quantize.FASTOCTREE).save(out, format="PNG", optimize=True)
    return out


def draw_dataset_augmentation_diagram() -> Path:
    img = Image.new("RGB", (1500, 760), "#F8FAFC")
    d = ImageDraw.Draw(img)
    d.text((30, 20), "How Golden Baselines & Sealed Held-Out Datasets Are Augmented (M1 -> M4 -> M5)", fill="#0F2440", font=_font(22, bold=True))
    d.text((30, 52), "Source: dataset_repository.py, field_review_repository.py, execution_repository.py, learning-loop.md", fill="#475569", font=_font(14))

    _box(d, (30, 100, 340, 270), "A. Immutable Golden Baseline", [
        "Repo fixtures/ & domain packs",
        "• Never edited to pass a test",
        "• Deterministic regression floor",
        "• Scored via idp fixture-score",
        "• Separate from tenant labels",
    ], "#FEF9C3", "#CA8A04")

    _box(d, (390, 100, 720, 270), "1. HITL Review & Correction", [
        "POST /v1/playground/occurrences/{id}/review",
        "• Action: CORRECT (with bbox/page)",
        "• Controlled reason_code confirmed",
        "• Original extraction never overwritten",
        "• JWT sub + tenant + consent_state",
    ], "#EFF6FF", "#2563EB")

    _box(d, (770, 100, 1110, 270), "2. Quality Adjudication Gate", [
        "POST /v1/field-decisions/{id}/adjudications",
        "• Admin assigns quality tier:",
        "  GOLD | REVIEWED | WEAK |",
        "  EXCLUDED | CONFLICTED",
        "• Only GOLD / REVIEWED corrections",
        "  can become learning labels",
    ], "#ECFDF5", "#059669")

    _box(d, (1160, 100, 1470, 270), "3. Immutable Learning Labels", [
        "POST /v1/field-adjudications/{id}/labels",
        "Table: learning_labels",
        "• Stores corrected_value + schema v1",
        "• Full lineage JSON: run_id,",
        "  occurrence_id, adjudication_id,",
        "  element_type, evidence_regions",
    ], "#F3E8FF", "#7C3AED")

    _arrow(d, (720, 185), (770, 185), "#059669", "adjudicate")
    _arrow(d, (1110, 185), (1160, 185), "#7C3AED", "mint label")

    _box(d, (30, 340, 720, 700), "4. Append-Only Dataset Augmentation (POST /v1/datasets)", [
        "Table: dataset_snapshots (DatasetRepository.create_dataset)",
        "• Admin passes dataset_name, label_ids[], and manifest (e.g. purpose: train | heldout)",
        "• Augmentation model: Datasets are NEVER mutated in place. Adding new adjudicated",
        "  labels creates a NEW dataset_snapshot row with a new deterministic SHA-256 pin:",
        "  label_set_sha256 = SHA256(sorted(unique(label_ids)))",
        "• Cross-tenant or missing label_ids are rejected with 404/409.",
        "• Consent enforcement: Candidate creation requires GOLD adjudication +",
        "  TENANT_TRAINING_ALLOWED or PLATFORM_ELEMENT_TRAINING_ALLOWED in signed JWT.",
    ], "#EFF6FF", "#1D4ED8")

    _box(d, (770, 340, 1470, 700), "5. Five Lineage-Grouped Evaluation Sets & Disjointness Enforcement", [
        "Architecture (docs/learning-loop.md) defines 5 separated dataset roles:",
        "  1. Development / Training Set — visible to pattern & candidate miners",
        "  2. Regression Bank — prevents breaking previously fixed document layouts",
        "  3. Sealed Acceptance (Held-Out) — suite_id must start with 'held-out:'",
        "  4. Blind Production Audit — sampled traffic for drift & safety regression",
        "  5. Challenge Sets — adversarial / low-legibility stress cases",
        "",
        "Hard SQL Disjointness Check in ReleaseRepository.create():",
        "  if set(train.label_ids) & set(heldout.label_ids):",
        "      raise ReleaseGateDenied('Held-out dataset overlaps training dataset')",
    ], "#FEF2F2", "#DC2626")

    _arrow(d, (1315, 270), (500, 340), "#1D4ED8", "sorted label_ids[]")
    _arrow(d, (720, 520), (770, 520), "#DC2626", "disjoint check")

    out = FIG_DIR / "custom_dataset_augmentation_flow.png"
    img.quantize(colors=48, method=Image.Quantize.FASTOCTREE).save(out, format="PNG", optimize=True)
    return out


def add_hyperlink(paragraph, text: str, url: str) -> None:
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    c = OxmlElement("w:color")
    c.set(qn("w:val"), "1D4ED8")
    rPr.append(c)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)
    new_run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def build_docx() -> Path:
    drive_figs = decode_drive_figures()
    promo_fig = draw_promotion_demotion_diagram()
    dataset_fig = draw_dataset_augmentation_diagram()

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    title = doc.add_heading("Iron Mountain InSight DXP — IDP Agentic Harness\nContinual Learning, Dataset Augmentation & Governed Promotion Guide", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT

    sub = doc.add_paragraph("Prepared: November 12, 2026 | Repository: asitsahoous/idp-platform (main) | Drive: IDP 2027 Strategy -> 03 · IDP Agentic Harness")
    sub.runs[0].font.color.rgb = RGBColor(71, 85, 105)

    # Section 1
    doc.add_heading("1. Executive Summary & Core Governance Invariants", level=1)
    doc.add_paragraph(
        "The IDP Platform separates the deterministic package execution runtime from the continual learning plane. "
        "During document processing, the LangGraph worker reads only immutable, SHA-256-pinned snapshots of platform "
        "element skills, type-by-element cells, and document-type packs. Reviewer corrections and adjudications are "
        "captured immediately in append-only tables, but they have zero direct mutation path to prompts, SKILL.md files, "
        "routing rules, or model weights. Improvements only reach runtime after passing through adjudicated labels, "
        "hash-pinned dataset snapshots, candidate generation, sealed held-out evaluation, independent administrator "
        "approval, and bounded shadow/canary rollout."
    )
    invariants = [
        "Runtime != Learning Plane: Capturing a correction or minting a label never mutates a live skill, cell, prompt, rule, or route.",
        "Identity & Consent from Signed JWT Only: Tenant ID, reviewer/approver identity, training consent (TENANT_TRAINING_ALLOWED / PLATFORM_ELEMENT_TRAINING_ALLOWED), and candidate_generation permission come strictly from verified OIDC JWT claims.",
        "Append-Only Custody & Lineage: Every deployed change requires an unbroken chain: source package -> execution run -> learning evidence -> GOLD/REVIEWED adjudication -> learning label -> dataset snapshot -> candidate -> held-out evaluation -> independent approval -> release pin.",
        "Golden Fixtures Are Sacrosanct: Repo evaluation fixtures under fixtures/ are never edited to make a test pass; new learning data enters via append-only learning_labels and dataset_snapshots.",
        "Human-Gated Promotion & Automatic Tripwire Demotion: Promotion requires a separate admin (approver != creator). Any custody, provenance, pin-mismatch, or critical-escape failure triggers immediate, irreversible demotion to DEMOTED.",
    ]
    for item in invariants:
        doc.add_paragraph(item, style="List Bullet")

    if "continual_learning_loop.png" in drive_figs:
        doc.add_heading("Figure 1: Official Harness Continual Learning Loop (Drive Figure)", level=2)
        doc.add_picture(str(drive_figs["continual_learning_loop.png"]), width=Inches(6.2))

    # Section 2
    doc.add_heading("2. System, Data & Agent Runtime Flows", level=1)
    doc.add_paragraph(
        "Each package upload enters through automatic intake or explicit contract binding, is persisted to PostgreSQL "
        "with a transactional outbox and lease fencing, and is executed by the durable LangGraph worker. Models are "
        "invoked strictly through ModelGateway to propose schema-bound candidates; deterministic verification and domain "
        "rules decide whether fields advance or park for HITL review."
    )
    if "package_graph.png" in drive_figs:
        doc.add_heading("Figure 2: LangGraph Durable Package Execution Graph", level=2)
        doc.add_picture(str(drive_figs["package_graph.png"]), width=Inches(6.2))
    if "harness_data_flow.png" in drive_figs:
        doc.add_heading("Figure 3: End-to-End Harness Data Flow", level=2)
        doc.add_picture(str(drive_figs["harness_data_flow.png"]), width=Inches(6.2))
    if "state_and_memory.png" in drive_figs:
        doc.add_heading("Figure 4: State, Short-Term Run Context & Long-Term Pattern Memory", level=2)
        doc.add_picture(str(drive_figs["state_and_memory.png"]), width=Inches(6.2))

    # Section 3
    doc.add_heading("3. Three-Layer Attribution Matrix & All Linked SKILL.md Files", level=1)
    doc.add_paragraph(
        "When a field is extracted or corrected, domains/registry.py (resolve_element_snapshot_refs) binds every field "
        "to three distinct layers so a single correction can attribute learning without cross-contaminating document types:"
    )
    tbl = doc.add_table(rows=4, cols=4)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Layer", "Candidate Kind", "What It Can Learn", "What It Must Never Learn"]
    for i, h in enumerate(headers):
        tbl.rows[0].cells[i].text = h
    rows_data = [
        ("1. Platform Element Skill", "ELEMENT_SKILL", "Generic table structure, OCR lines, checkbox marks, key-value geometry, presence mechanics", "Document-type semantics, business rules, or tenant-specific secrets (requires PLATFORM_ELEMENT_TRAINING_ALLOWED)"),
        ("2. Type x Element Cell", "TYPE_ELEMENT_CELL", "Scoped extraction behavior for one element kind inside one specific document type", "Generic element mechanics or rules copied across unrelated document types"),
        ("3. Document Type Pack", "DOCUMENT_TYPE", "Schema fields, normalization, abstention, validation, and classification markers", "Lessons from other document types"),
    ]
    for r_idx, row_vals in enumerate(rows_data, start=1):
        for c_idx, val in enumerate(row_vals):
            tbl.rows[r_idx].cells[c_idx].text = val

    if "knowledge_matrix.png" in drive_figs:
        doc.add_heading("Figure 5: Knowledge Matrix — Element Skills x Document Types", level=2)
        doc.add_picture(str(drive_figs["knowledge_matrix.png"]), width=Inches(6.2))

    REPO = "https://github.com/asitsahoous/idp-platform/blob/main"
    doc.add_heading("3.1 Platform Element SKILL.md Files (v1)", level=2)
    element_skills = [
        ("checkbox_marks", f"{REPO}/src/idp_platform/elements/checkbox_marks/v1/SKILL.md", "Detect selected, unselected, and ambiguous mark states with region evidence."),
        ("derived", f"{REPO}/src/idp_platform/elements/derived/v1/SKILL.md", "Compute or reconcile derived totals/weights from grounded source elements."),
        ("free_text", f"{REPO}/src/idp_platform/elements/free_text/v1/SKILL.md", "Locate narrative clauses, declarations, and multi-line text blocks."),
        ("handwriting", f"{REPO}/src/idp_platform/elements/handwriting/v1/SKILL.md", "Bounded handwritten entry reading with strict legibility/abstention thresholds."),
        ("key_value", f"{REPO}/src/idp_platform/elements/key_value/v1/SKILL.md", "Associate visible labels with candidate values in form-like regions."),
        ("presence", f"{REPO}/src/idp_platform/elements/presence/v1/SKILL.md", "Verify signature, stamp, or endorsement presence within expected regions."),
        ("table", f"{REPO}/src/idp_platform/elements/table/v1/SKILL.md", "Row/column structure, line-item cells, headers, and summary rows."),
        ("text", f"{REPO}/src/idp_platform/elements/text/v1/SKILL.md", "Single-span text tokens, identifiers, dates, and reference numbers."),
    ]
    for name, url, desc in element_skills:
        p = doc.add_paragraph(style="List Bullet")
        add_hyperlink(p, f"elements/{name}/v1/SKILL.md", url)
        p.add_run(f" — {desc}")

    doc.add_heading("3.2 Trade Finance Document Type SKILL.md Files (v1)", level=2)
    type_skills = [
        ("bill_of_lading", f"{REPO}/src/idp_platform/domains/trade_finance/bill_of_lading/v1/SKILL.md", "Ocean/multimodal transport contract fields, ports, weights, and carrier evidence."),
        ("certificate_of_origin", f"{REPO}/src/idp_platform/domains/trade_finance/certificate_of_origin/v1/SKILL.md", "Origin country, exporter/consignee, chamber certification, and goods linkage."),
        ("commercial_invoice", f"{REPO}/src/idp_platform/domains/trade_finance/commercial_invoice/v1/SKILL.md", "Invoice identifiers, currency, line totals, beneficiary/applicant, and Incoterms."),
        ("documentary_credit", f"{REPO}/src/idp_platform/domains/trade_finance/documentary_credit/v1/SKILL.md", "MT700 / LC terms, expiry, tolerance, required document list, and conditions."),
        ("insurance_document", f"{REPO}/src/idp_platform/domains/trade_finance/insurance_document/v1/SKILL.md", "Coverage amount, coverage basis %, insured party, risks covered, and voyage."),
        ("packing_list", f"{REPO}/src/idp_platform/domains/trade_finance/packing_list/v1/SKILL.md", "Package counts, gross/net weights, marks & numbers, and item breakdown."),
    ]
    for name, url, desc in type_skills:
        p = doc.add_paragraph(style="List Bullet")
        add_hyperlink(p, f"domains/trade_finance/{name}/v1/SKILL.md", url)
        p.add_run(f" — {desc}")

    # Section 4
    doc.add_heading("4. How Golden & Held-Out Datasets Are Augmented", level=1)
    doc.add_paragraph(
        "A frequent question is how the golden dataset is updated or expanded over time. The platform enforces a strict "
        "distinction between (A) Static Repo Golden Fixtures (under fixtures/ and domains/.../v1/, which are never modified "
        "by runtime or tests) and (B) Dynamic Governed Label & Dataset Snapshots in PostgreSQL (migrations 004, 013)."
    )
    aug_steps = [
        "Step 1 — Field Occurrence & Reviewer Correction (M4): When an operator reviews a run in Studio (POST /v1/playground/occurrences/{occurrence_id}/review), only an explicit CORRECT action with a confirmed controlled reason_code (e.g., OCR_ERROR, LAYOUT_SHIFT, MISSING_VALUE) records a correction value and bounded evidence box.",
        "Step 2 — Quality Adjudication Gate: Raw reviewer corrections are NOT automatically training labels. An authorized admin/adjudicator calls POST /v1/field-decisions/{decision_id}/adjudications to stamp a status: GOLD, REVIEWED, WEAK, EXCLUDED, or CONFLICTED.",
        "Step 3 — Minting Immutable Learning Labels: Calling POST /v1/field-adjudications/{adjudication_id}/labels (DatasetRepository.create_label) verifies that the decision is a CORRECT action with status in {GOLD, REVIEWED}. Accepts, abstentions, escalations, and WEAK/EXCLUDED/CONFLICTED records are rejected. Valid records become immutable rows in learning_labels with full lineage.",
        "Step 4 — Augmenting Datasets via New Hash-Pinned Snapshots: Datasets (dataset_snapshots) are never edited in place. To augment a training or held-out set with newly adjudicated labels, an admin calls POST /v1/datasets with the expanded list of label_ids. The server sorts the UUIDs and computes label_set_sha256 = SHA256(sorted(label_ids)), creating a new immutable snapshot.",
        "Step 5 — Five Separated Evaluation Sets & Disjointness Enforcement: Per docs/learning-loop.md, datasets are partitioned by lineage into (1) Development/Train, (2) Regression Bank, (3) Sealed Held-Out Acceptance (suite_id starting with 'held-out:'), (4) Blind Production Audit, and (5) Challenge Sets. When creating a release (POST /v1/releases), ReleaseRepository.create() rejects the request with 409 ReleaseGateDenied if training_dataset_id and heldout_dataset_id share even a single label_id.",
    ]
    for s in aug_steps:
        doc.add_paragraph(s, style="List Bullet")

    doc.add_heading("Figure 6: Golden Baseline vs. Append-Only Label & Dataset Augmentation Flow", level=2)
    doc.add_picture(str(dataset_fig), width=Inches(6.3))

    # Section 5
    doc.add_heading("5. Candidate Promotion, Shadow/Canary Routing, Rollback & Demotion", level=1)
    doc.add_paragraph(
        "The M5.4 / M5.5 promotion plane (src/idp_platform/api/promotion.py and src/idp_platform/storage/release_repository.py) "
        "implements a strict 9-state machine: DRAFT -> EVALUATED | INCONCLUSIVE -> APPROVED -> SHADOW -> CANARY -> ACTIVE, "
        "plus terminal states ROLLED_BACK and DEMOTED."
    )
    promo_steps = [
        "1. Candidate Creation: Derived either from a GOLD learning_evidence_event (POST /v1/learning-candidates) or from aggregated long-term pattern memory once a failure slice reaches >= 3 occurrences (POST /v1/playground/patterns/aggregate -> POST /v1/playground/patterns/{snapshot_id}/proposals). Requires training consent + candidate_generation permission in the JWT.",
        "2. Release Snapshot (DRAFT): POST /v1/releases binds candidate_id, training_dataset_id, heldout_dataset_id, and runtime_config (including canary_percent). Verifies training consent and zero overlap between train and held-out label sets.",
        "3. Held-Out Evaluation Gate (EVALUATED vs. INCONCLUSIVE): POST /v1/releases/{id}/evaluations judges the evaluation server-side. Any critical_escape or downstream_decision_correct=False causes FAIL (stays INCONCLUSIVE). Every document type in the held-out set must meet the minimum stratum size (default 3 labels/type via IDP_HELDOUT_MIN_PER_TYPE). Model-backed releases must also supply a valid calibration_digest (ECE <= 0.10, n >= 50, <= 30 days old).",
        "4. Four-Score Evaluation Scorecard (Rule 0 — No Combined Score): Extraction Quality (exact match, completeness, omission vs. fabrication separated), Escape Safety (veto gate), Calibration & Routing (ECE), and Economics (fully loaded cost per accepted page).",
        "5. Dual-Admin Approval (APPROVED): POST /v1/releases/{id}/approval requires state == EVALUATED, learning_freeze == False, and approver_id != created_by (creator cannot self-approve). Computes and locks snapshot_sha256 over the entire release + dataset + evaluation bundle.",
        "6. Shadow Mode (SHADOW): POST /v1/releases/{id}/transitions with to_state='SHADOW'. You cannot skip SHADOW to jump straight to CANARY. In SHADOW, POST /v1/releases/{id}/route evaluates deterministically but always returns served=False, authority='NONE'.",
        "7. Bounded Canary & Active Serving (CANARY -> ACTIVE): Transitioning to CANARY routes a deterministic hash bucket sha256(release_id:subject_key) % 100 < canary_percent (capped at 1–25%) with authority='BOUNDED'. Before every routing decision, the server recomputes snapshot_sha256.",
        "8. Automatic Tripwire Demotion (DEMOTED): Seven tripwires (CUSTODY_FAILURE, PROVENANCE_FAILURE, INVALID_PIN, CRITICAL_ESCAPE, IMMUTABLE_RULE_VIOLATION, SAFETY_REGRESSION, OPERATIONAL_DEGRADATION) immediately and irreversibly transition any APPROVED/SHADOW/CANARY/ACTIVE release to DEMOTED with authority='NONE'. If an out-of-band evaluation or pin change alters snapshot_sha256, the next /route call automatically fires INVALID_PIN and demotes the release.",
        "9. Explicit Rollback & Learning Freeze: Admins can transition any release to ROLLED_BACK, or call POST /v1/learning-freeze (FREEZE/UNFREEZE) to halt all approvals, transitions, and canary serving across a tenant while baseline pins continue running.",
    ]
    for s in promo_steps:
        doc.add_paragraph(s, style="List Bullet")

    doc.add_heading("Figure 7: Promotion, Shadow/Canary, Rollback & Automatic Tripwire Demotion State Machine", level=2)
    doc.add_picture(str(promo_fig), width=Inches(6.3))

    if "walkthrough_governance.png" in drive_figs:
        doc.add_heading("Figure 8: Governance Walkthrough (Drive Architecture Figure)", level=2)
        doc.add_picture(str(drive_figs["walkthrough_governance.png"]), width=Inches(6.2))
    if "walkthrough_failure.png" in drive_figs:
        doc.add_heading("Figure 9: Failure Path & Safety Demotion Walkthrough (Drive Architecture Figure)", level=2)
        doc.add_picture(str(drive_figs["walkthrough_failure.png"]), width=Inches(6.2))

    # Section 6
    doc.add_heading("6. Laptop Closed-Loop Proof (ContinualLearningLoop & Tenant Overlays)", level=1)
    doc.add_paragraph(
        "In addition to the full PostgreSQL M4/M5 governance APIs (verified end-to-end in tests/acceptance/test_m5_learning_loop.py), "
        "the repository includes a fast, self-contained evaluation harness (scripts/run_continual_learning_eval.py) that proves "
        "both document-type classification learning and element field-extraction learning raise held-out accuracy across iterations "
        "without modifying files on disk:"
    )
    loop_bullets = [
        "Iteration 0 (Baseline): Scores held-out documents in samples/continual_learning/loop_corpus.json using only static pinned markers and regexes.",
        "Capture Train Errors: ContinualLearningLoop.capture_corrections() records misclassified document headings and missed field spans on the train split as pending GOLD corrections.",
        "Mine & Promote Tenant Overlays: ContinualLearningLoop.promote() runs mine_type_markers() (voting across multi-word heading n-grams that do not fire on competing types) and mine_field_pattern() (deriving regex extractors from grounded quotes), activating them in the tenant-scoped overlay registry (learning/overlays.py).",
        "Re-Score Held-Out (Iterations 1–2): Re-evaluates the unseen held-out split under tenant_scope(tenant_id) and asserts strictly higher document-type and element extraction accuracy.",
    ]
    for b in loop_bullets:
        doc.add_paragraph(b, style="List Bullet")

    # Section 7
    doc.add_heading("7. Complete Reference Directory (Clickable Links)", level=1)
    doc.add_paragraph("Use the links below to open every specification, code module, acceptance test, and Google Drive folder directly:")

    ref_links = [
        ("Continuous Learning & Agent Runtime Design", f"{REPO}/docs/learning-loop.md"),
        ("M4 Field Review & Adjudication Spec", f"{REPO}/docs/m4-field-review.md"),
        ("M4 Labels & Dataset Snapshots Spec (Golden Augmentation)", f"{REPO}/docs/m4-label-datasets.md"),
        ("M4 Candidate Foundation Spec", f"{REPO}/docs/m4-candidate-foundation.md"),
        ("M5 Playground, Promotion & Canary Plan", f"{REPO}/docs/m5-playground-promotion-plan.md"),
        ("M5 Operations, Audit Chain & Recovery Spec", f"{REPO}/docs/m5-operations.md"),
        ("Four-Score Evaluation Scorecard Proposal", f"{REPO}/docs/scorecard-proposal.md"),
        ("Document-Type Taxonomy & Unknown-Type Onboarding", f"{REPO}/docs/document-type-taxonomy.md"),
        ("Promotion & Tripwire API (src/idp_platform/api/promotion.py)", f"{REPO}/src/idp_platform/api/promotion.py"),
        ("Release State Machine & Held-Out Gates (src/idp_platform/storage/release_repository.py)", f"{REPO}/src/idp_platform/storage/release_repository.py"),
        ("Label & Dataset Snapshot Repository (src/idp_platform/storage/dataset_repository.py)", f"{REPO}/src/idp_platform/storage/dataset_repository.py"),
        ("Pattern Memory Repository (src/idp_platform/storage/pattern_repository.py)", f"{REPO}/src/idp_platform/storage/pattern_repository.py"),
        ("Domain & Element Skill Pin Registry (src/idp_platform/domains/registry.py)", f"{REPO}/src/idp_platform/domains/registry.py"),
        ("Closed-Loop Continual Learning Harness (src/idp_platform/learning/loop.py)", f"{REPO}/src/idp_platform/learning/loop.py"),
        ("Tenant Overlay Miner & Registry (src/idp_platform/learning/overlays.py)", f"{REPO}/src/idp_platform/learning/overlays.py"),
        ("End-to-End Learning Loop Acceptance Test (tests/acceptance/test_m5_learning_loop.py)", f"{REPO}/tests/acceptance/test_m5_learning_loop.py"),
        ("Promotion & Tripwire Acceptance Test (tests/acceptance/test_m5_promotion.py)", f"{REPO}/tests/acceptance/test_m5_promotion.py"),
        ("Google Drive — IDP 2027 Strategy Root Folder", "https://drive.google.com/drive/folders/1Jid0SQGOoEuakxmWTRl3PbArAEl-Nkel"),
        ("Google Drive — 03 · IDP Agentic Harness Folder", "https://drive.google.com/drive/folders/1YBsXBxaFTxHN10x2KOD0pUb15mj-T3UP"),
        ("Google Drive — 01 · Architecture Figures Folder", "https://drive.google.com/drive/folders/1n1zcJGiUQyHRVpcf-WmS3hiBhGOBZmpn"),
        ("Google Drive — 04 · GitHub idp-platform Engineering Sync Folder", "https://drive.google.com/drive/folders/1566YOAiY9PAtOXmLRclCAXAF_G2Qa7FP"),
        ("Google Drive — Epic 11 · Label Flywheel PRD Screens", "https://drive.google.com/drive/folders/1FhIm5dhAZ1i81EsxbRAY1eCMoF1TYOJq"),
    ]
    for label, url in ref_links:
        p = doc.add_paragraph(style="List Bullet")
        add_hyperlink(p, label, url)
        p.add_run(f" ({url})")

    out_repo = ROOT / "docs" / "IDP_Continual_Learning_Harness_Guide.docx"
    doc.save(str(out_repo))
    artifacts_dir = Path("/opt/cursor/artifacts")
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    out_art = artifacts_dir / "IDP_Continual_Learning_Harness_Guide.docx"
    doc.save(str(out_art))
    print(f"Saved Word doc to {out_repo} ({out_repo.stat().st_size} bytes) and {out_art}")
    return out_repo


if __name__ == "__main__":
    build_docx()
