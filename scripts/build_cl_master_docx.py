"""Build the continual-learning harness master guide (Word).

Reads the rendered figures in docs/figures/continual-learning/ and writes
docs/IDP_Continual_Learning_Master_Guide.docx. Run scripts/render_cl_figures.py first
when the figures change. Every status label in the guide is checked against the
code and docs as of 2026-11-12.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures" / "continual-learning"
OUT = ROOT / "docs" / "IDP_Continual_Learning_Master_Guide.docx"
ARTIFACTS = Path("/opt/cursor/artifacts")

REPO = "https://github.com/asitsahoous/idp-platform"
BRANCH = "main"
PR_URL = "https://github.com/asitsahoous/idp-platform"
BLOB = f"{REPO}/blob/{BRANCH}"

DRIVE_FOLDERS = {
    "Strategy root": "https://drive.google.com/drive/folders/1Jid0SQGOoEuakxmWTRl3PbArAEl-Nkel",
    "04 · GitHub idp-platform engineering sync": "https://drive.google.com/drive/folders/1566YOAiY9PAtOXmLRclCAXAF_G2Qa7FP",
    "03 · IDP Agentic Harness": "https://drive.google.com/drive/folders/1YBsXBxaFTxHN10x2KOD0pUb15mj-T3UP",
    "01 · Figures": "https://drive.google.com/drive/folders/1n1zcJGiUQyHRVpcf-WmS3hiBhGOBZmpn",
    "Epic 11 · label flywheel": "https://drive.google.com/drive/folders/1FhIm5dhAZ1i81EsxbRAY1eCMoF1TYOJq",
}

BLUE = RGBColor(0x1D, 0x4E, 0xD8)
INK = RGBColor(0x0F, 0x24, 0x40)
MUTED = RGBColor(0x47, 0x55, 0x69)
RED = RGBColor(0xB9, 0x1C, 0x1C)

INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def add_hyperlink(paragraph, text: str, url: str) -> None:
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1D4ED8")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.append(color)
    rpr.append(underline)
    run.append(rpr)
    text_el = OxmlElement("w:t")
    text_el.text = text
    text_el.set(qn("xml:space"), "preserve")
    run.append(text_el)
    link.append(run)
    paragraph._p.append(link)


def rich(paragraph, text: str, size: float | None = None, color: RGBColor | None = None, italic: bool = False) -> None:
    for token in INLINE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(9)
        elif token.startswith("[") and "](" in token:
            label, url = token[1:-1].split("](", 1)
            add_hyperlink(paragraph, label.replace("`", ""), url.rstrip(")"))
            continue
        else:
            run = paragraph.add_run(token)
        if size and not (token.startswith("`")):
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
        if italic:
            run.italic = True


def shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def para(doc, text: str, size: float | None = None, color: RGBColor | None = None,
         italic: bool = False, space_after: int = 6, keep_next: bool = False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = keep_next
    rich(p, text, size=size, color=color, italic=italic)
    return p


def bullets(doc, items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        rich(p, item)


def numbered(doc, items: list[str]) -> None:
    for i, item in enumerate(items, start=1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.3)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.space_after = Pt(3)
        rich(p, f"{i}.  {item}")


def table(doc, headers: list[str], rows: list[list[str]], widths: list[float], font_size: float = 8.5) -> None:
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.width = Inches(widths[i])
        cell.text = ""
        p = cell.paragraphs[0]
        run = p.add_run(h)
        run.bold = True
        run.font.size = Pt(font_size)
        shade(cell, "DCE6F1")
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].width = Inches(widths[i])
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            rich(p, value, size=font_size)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def callout(doc, title: str, text: str, fill: str = "FEF2F2", title_color: RGBColor = RED) -> None:
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    cell.width = Inches(6.7)
    shade(cell, fill)
    p = cell.paragraphs[0]
    run = p.add_run(title)
    run.bold = True
    run.font.color.rgb = title_color
    p2 = cell.add_paragraph()
    rich(p2, text, size=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(doc, filename: str, number: str, caption: str, status: str, width: float = 6.5) -> None:
    path = FIG / filename
    if not path.exists():
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    cap.paragraph_format.space_after = Pt(10)
    r = cap.add_run(f"Figure {number}. ")
    r.bold = True
    r.font.size = Pt(9)
    rich(cap, f"{caption} Status: {status}. Source file: `docs/figures/continual-learning/{filename}`.", size=9, color=MUTED)


def add_page_number_footer(section) -> None:
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("IDP Continual Learning Harness · Master Guide · Verified 2026-11-12 · Page ")
    run.font.size = Pt(8)
    run.font.color.rgb = MUTED
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "16")
    rpr.append(sz)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    p._p.append(fld)


def heading(doc, text: str, level: int = 1) -> None:
    h = doc.add_heading(text, level=level)
    h.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    h.paragraph_format.keep_with_next = True


def build() -> Path:
    doc = Document()
    styles = doc.styles
    styles["Normal"].font.name = "Calibri"
    styles["Normal"].font.size = Pt(10.5)
    for name, size in (("Heading 1", 16), ("Heading 2", 12.5), ("Heading 3", 11)):
        styles[name].font.name = "Calibri"
        styles[name].font.size = Pt(size)
        styles[name].font.color.rgb = INK
    for section in doc.sections:
        section.left_margin = section.right_margin = Inches(0.85)
        section.top_margin = section.bottom_margin = Inches(0.8)
        add_page_number_footer(section)

    t = doc.add_paragraph()
    rich(t, "**IDP Continual Learning Harness**", size=24, color=INK)
    t2 = doc.add_paragraph()
    rich(t2, "Master guide: runtime, learning plane, skill files, agent context, promotion and demotion, dataset augmentation",
         size=13, color=MUTED)

    table(doc, ["Item", "Detail"], [
        ["Date", "November 12, 2026 (America/New_York)"],
        ["Repository", f"[asitsahoous/idp-platform]({REPO})"],
        ["Verified against", f"Branch `{BRANCH}` ([PR #40]({PR_URL})). Code, tests and docs as they stand on this branch."],
        ["Audience", "Engineers and reviewers who did not build the harness."],
        ["Status labels", "**IMPLEMENTED**: in code and exercised by a test, script or verified run. "
                          "**PARTIAL**: some of it is in code. **PLANNED**: in docs only. "
                          "**GAP**: verified absent. **DESIGN REFERENCE**: target-architecture image from Google Drive, not repo state."],
    ], [1.5, 5.2])

    heading(doc, "Contents", 1)
    numbered(doc, [
        "Executive summary",
        "System and agent context",
        "One document through the runtime",
        "Skill files and the three learning levels",
        "Capture, review and adjudication",
        "Golden baseline and dataset augmentation",
        "Candidates and pattern memory",
        "Evaluation gates",
        "Promotion, shadow, canary, rollback and demotion",
        "What changes the runtime today",
        "Closed-loop evaluation on the laptop",
        "Code and API map",
        "Corrections to the earlier Word guide",
        "Status and open gaps",
        "Reference links",
        "Glossary and figure index",
    ])

    # 1
    heading(doc, "1. Executive summary", 1)
    bullets(doc, [
        "The harness has two planes. The **runtime plane** processes document packages with pinned, versioned skill files. "
        "The **learning plane** turns reviewer corrections into labels, dataset snapshots, candidates, held-out evaluations and release records.",
        "Nothing in the learning plane edits a skill file, prompt, route, model or rule at run time. The worker reads pinned snapshots. "
        "Skill files change only through reviewed repository changes.",
        "**IMPLEMENTED:** evidence capture, field review and adjudication, labels, dataset snapshots, candidate drafting, release records "
        "with gates, server-side evaluation judging, separate-admin approval, shadow and canary decision records, automatic INVALID_PIN "
        "demotion, learning freeze, audit export, and a laptop closed-loop evaluation.",
        "On the synthetic corpus, document-type accuracy went from 0% to 100% and element accuracy from 9.1% to 100%. "
        "Both are measured. The corpus is designed so the baseline is weak, so these numbers show the loop mechanics work. They are not production accuracy.",
        "**Key gap, verified in code:** a release reaching ACTIVE or CANARY does not change what the worker produces. No runtime code reads release "
        "state, routing decisions or candidate pins. The one learning output that reaches the runtime today is an approved tenant document-type onboarding, "
        "which writes markers and regex patterns to tenant overlays that the worker loads.",
        "**Planned or proposal only:** five separate evaluation sets, blind production audit sampling, a monthly fine-tuning loop, the four-score "
        "scorecard as a gate, and automatic detection for six of the seven tripwire reason codes.",
    ])
    callout(doc, "What a promotion does today",
            "It records a governed decision: who approved it, the snapshot digest that was locked, and the routing decisions made in shadow or canary. "
            "It does not install anything into the worker. Turning a promoted candidate into a changed runtime needs a separate, reviewed change to a "
            "pinned skill version, and the repository has no implemented path for that step.")

    # 2
    heading(doc, "2. System and agent context", 1)
    para(doc, "Figure 1 shows what runs the harness and which parts are development process only. The table lists each component "
              "and what it is verified to do.")
    figure(doc, "01-system-context.png", "1", "System and agent context.", "as labeled in the figure")
    table(doc, ["Component", "Role", "Where", "Status"], [
        ["Studio playground and review surface", "Upload, run inspection, field review, onboarding decision",
         "`src/idp_platform/api/playground.py`, `/review/packages/{run_id}` in `api/app.py`", "IMPLEMENTED"],
        ["API service", "OIDC JWT auth, intake, governance endpoints", "`src/idp_platform/api/app.py`, `api/promotion.py`", "IMPLEMENTED"],
        ["Worker (LangGraph)", "Durable package graph with review interrupt and rollup",
         "`src/idp_platform/runtime/worker.py`, `runtime/pipeline.py`", "IMPLEMENTED"],
        ["Registry pins", "Element skills, type packs, type cells, retry and routing profiles; snapshot digests",
         "`src/idp_platform/elements/`, `src/idp_platform/domains/`", "IMPLEMENTED"],
        ["ModelGateway", "Single channel for model calls with idempotency records; fixture provider by default",
         "`src/idp_platform/providers/`", "IMPLEMENTED"],
        ["Evidence, review and adjudication", "Append-only learning evidence and field review decisions",
         "`src/idp_platform/storage/execution_repository.py`, `storage/field_review_repository.py`", "IMPLEMENTED"],
        ["Labels and dataset snapshots", "CORRECT labels from GOLD or REVIEWED adjudication; SHA-256 label digests",
         "`src/idp_platform/storage/dataset_repository.py`", "IMPLEMENTED"],
        ["Candidates and pattern memory", "Learning candidate drafts; pattern aggregation and proposals",
         "`storage/execution_repository.py`, `storage/pattern_repository.py`", "IMPLEMENTED"],
        ["Release lifecycle", "Release records, evaluations, approval, transitions, routing, tripwires, freeze",
         "`src/idp_platform/storage/release_repository.py`, `api/promotion.py`", "IMPLEMENTED (governance records)"],
        ["Tenant overlays", "Markers and patterns from approved tenant onboarding, loaded by the worker",
         "`src/idp_platform/learning/tenant_overlays.py`, `storage/tenant_type_repository.py`", "IMPLEMENTED"],
        ["Closed-loop evaluation", "Mine, activate, re-score on the synthetic corpus",
         "`src/idp_platform/learning/loop.py`, `scripts/run_continual_learning_eval.py`", "IMPLEMENTED (synthetic)"],
        ["Operations", "Metrics, hash-chained audit export, recovery report", "`src/idp_platform/api/ops.py`, `docs/m5-evaluation-gates-promotion-ops.md`", "IMPLEMENTED"],
        ["Blind audit, fine-tuning, examination agent", "Planned capabilities", "`docs/learning-loop.md`, `docs/rule-catalog-and-discrepancy-engine.md`", "PLANNED"],
    ], [1.6, 2.2, 2.2, 1.0])

    heading(doc, "2.1 Which agents exist", 2)
    bullets(doc, [
        "**The runtime has no autonomous agent.** The graph is a fixed set of nodes. A model may propose schema-bound values. Deterministic checks decide. "
        "Human review is an interrupt. The \"examination agent\" in `docs/rule-catalog-and-discrepancy-engine.md` is planned. Under the doc's rules it "
        "may not override grounding or auto-accept a packet.",
        "**Development agents** (Cursor, Codex, VS Code) change the repository under [`docs/multi-editor-development.md`]"
        f"({BLOB}/docs/multi-editor-development.md) (one module per branch, review, PR) and "
        f"[`docs/model-reasoning-allocation.md`]({BLOB}/docs/model-reasoning-allocation.md) (model tier by risk). They are not part of the runtime.",
        "**Handoff files** for development agents: `CURSOR_HANDOFF.md` (invariants; read first), `STATUS.md`, `PLAN.md`, `BUILD_LOG.md`.",
        "The IDE skills under `~/.cursor/skills-cursor` are tooling for the development agent. The IDP worker does not use them.",
    ])

    # 3
    heading(doc, "3. One document through the runtime", 1)
    para(doc, "Figure 3 shows one package through both planes. Steps 1 to 6 are runtime. Steps 7 to 12 are the governed learning steps "
              "that follow a reviewer correction. Step 13 marks the gap described in section 10.")
    figure(doc, "03-document-sequence.png", "3", "One document through the harness, with the runtime and learning steps in order.", "IMPLEMENTED for steps 1–12; step 13 is GAP")
    para(doc, "The runtime graph has a durable checkpoint at each transition and a review interrupt. The design reference below lays out the "
              "intended package graph. It is a target design, so it differs from the repo in places. For example, the design names Gemini on "
              "Vertex AI as the initial model channel, while the repo's default is a fixture provider.")
    figure(doc, "drive-fig10-package-graph.png", "DR-10", "Package graph on LangGraph (Drive figure 10). Design reference, not repo state.",
           "DESIGN REFERENCE", 6.5)
    figure(doc, "drive-fig03-runtime-data-flow.png", "DR-3", "Runtime data flow for the local presentation example (Drive figure 3). Design reference.",
           "DESIGN REFERENCE", 6.5)

    # 4
    heading(doc, "4. Skill files and the three learning levels", 1)
    para(doc, "A correction can be attributed to one of three levels. The loop must attribute each candidate to a level, and a candidate "
              "is created at that level only. Each level has its own scope, its own candidate kind and its own consent rule.")
    table(doc, ["Level", "What it covers", "Candidate kind (API)", "Consent and eligibility (code)", "Status"], [
        ["Platform element skill", "How one element type (table, key-value, text…) is read, for every document type",
         "`ELEMENT_SKILL`", "Needs GOLD evidence, `candidate_generation` permission and `PLATFORM_ELEMENT_TRAINING_ALLOWED` consent; must not name a document type", "IMPLEMENTED (candidate draft only)"],
        ["Type × element cell", "How one element behaves inside one document type",
         "`TYPE_ELEMENT_CELL`", "Needs GOLD evidence, `candidate_generation` permission, tenant or platform training consent, and a document type that matches the evidence", "IMPLEMENTED (candidate draft only)"],
        ["Document type pack", "Markers, routing, retry and type-level guidance for one document type",
         "`DOCUMENT_TYPE`", "Needs a proposed `document_type_id` and tenant or platform training consent", "IMPLEMENTED (candidate draft only)"],
    ], [1.25, 2.0, 1.2, 1.7, 1.2])
    para(doc, "**Releases do not accept these three kinds directly.** The release request only takes `PATTERN_PROPOSAL` or `LEARNING_CANDIDATE` "
              "(`src/idp_platform/api/promotion.py`). Also, the continual loop in `learning/loop.py` mines type markers and field patterns. It does not produce "
              "element-level or cell-level candidates. The three levels therefore exist as candidate kinds, but the loop covers only part of them.")
    para(doc, "Design reference: the Drive knowledge matrix shows the same three-level idea as a grid of types by elements, with example rows for "
              "Form 1040, FNOL and W-2 documents. Those rows are not in this repo.")
    figure(doc, "drive-fig05-knowledge-matrix.png", "DR-5", "Knowledge matrix of types by elements (Drive figure 5). Design reference, including example rows not in this repo.",
           "DESIGN REFERENCE", 6.5)

    heading(doc, "4.1 Element skill files (platform level, 8 files, all v1)", 2)
    para(doc, "Summaries below are taken from each file's own text. Each file lives at `src/idp_platform/elements/<name>/v1/SKILL.md`.", size=9.5)
    table(doc, ["Element", "File", "What the file says"], [
        ["checkbox_marks", f"[SKILL.md]({BLOB}/src/idp_platform/elements/checkbox_marks/v1/SKILL.md)",
         "Classifies a mark crop as checked, unchecked, ambiguous or obscured. Ambiguous is a valid output and routes through policy. No meaning is inferred for a document type."],
        ["derived", f"[SKILL.md]({BLOB}/src/idp_platform/elements/derived/v1/SKILL.md)",
         "Computes a value only from declared, evidenced inputs with deterministic code. Keeps the formula and provenance. A model must not create a derived value."],
        ["free_text", f"[SKILL.md]({BLOB}/src/idp_platform/elements/free_text/v1/SKILL.md)",
         "Reads a bounded narrative region with span provenance. No legal or commercial interpretation."],
        ["handwriting", f"[SKILL.md]({BLOB}/src/idp_platform/elements/handwriting/v1/SKILL.md)",
         "Transcribes segmented handwritten line crops conservatively, with per-line confidence. Abstains when a line is unreadable."],
        ["key_value", f"[SKILL.md]({BLOB}/src/idp_platform/elements/key_value/v1/SKILL.md)",
         "Associates visible labels with candidate values in form-like regions and keeps both as evidence. Field semantics belong to the type lane."],
        ["presence", f"[SKILL.md]({BLOB}/src/idp_platform/elements/presence/v1/SKILL.md)",
         "Decides whether an expected signature, stamp, endorsement, document or mark is visibly present. Not authenticity or legal validity."],
        ["table", f"[SKILL.md]({BLOB}/src/idp_platform/elements/table/v1/SKILL.md)",
         "Detects grid structure (rows, columns, merged cells, repeated headers, continuation) with cell evidence. Does not decide what the table means."],
        ["text", f"[SKILL.md]({BLOB}/src/idp_platform/elements/text/v1/SKILL.md)",
         "Reads one bounded text region and returns the literal content with region evidence. No field meaning and no normalization."],
    ], [1.1, 2.0, 3.6])

    heading(doc, "4.2 Document type skill files (type level, 6 Trade Finance files, all v1)", 2)
    table(doc, ["Document type", "File", "What the file says"], [
        ["bill_of_lading", f"[SKILL.md]({BLOB}/src/idp_platform/domains/trade_finance/bill_of_lading/v1/SKILL.md)",
         "Extracts the fields declared in the type schema from the canonical parse artifact, with evidence. Covers the draft or copy flag, party blocks (a notify party is not promoted into a blank consignee), identifiers and endorsement logic for order bills."],
        ["certificate_of_origin", f"[SKILL.md]({BLOB}/src/idp_platform/domains/trade_finance/certificate_of_origin/v1/SKILL.md)",
         "Reads only the elements the contract declares. Keeps checkbox ambiguity and stamp-presence evidence. Does not infer authority or validity."],
        ["commercial_invoice", f"[SKILL.md]({BLOB}/src/idp_platform/domains/trade_finance/commercial_invoice/v1/SKILL.md)",
         "Extracts declared labeled fields (invoice number, beneficiary, currency, total, ports) with regions. Does not take the beneficiary from the buyer block. Cross-document comparisons belong to packet rules, not this file."],
        ["documentary_credit", f"[SKILL.md]({BLOB}/src/idp_platform/domains/trade_finance/documentary_credit/v1/SKILL.md)",
         "Extracts the MT700 core tags needed for UCP cross-document checks: beneficiary, amount, tolerance, ports, shipment date, with evidence anchors."],
        ["insurance_document", f"[SKILL.md]({BLOB}/src/idp_platform/domains/trade_finance/insurance_document/v1/SKILL.md)",
         "Uses the Text skill on declared sources. Keeps the quote and region. Abstains or fails closed when a source is absent or the label does not match. Makes no sufficiency judgment."],
        ["packing_list", f"[SKILL.md]({BLOB}/src/idp_platform/domains/trade_finance/packing_list/v1/SKILL.md)",
         "Extracts the declared beneficiary and packing-list reference. Gross weight is derived only by summing evidenced goods rows; a printed total is a cross-check."],
    ], [1.3, 2.0, 3.4])

    heading(doc, "4.3 How skill files take effect", 2)
    bullets(doc, [
        "A skill file is read when a snapshot is built. The registry records a digest for each pinned reference, and each run records the snapshot it used.",
        "The graph never writes to a skill file. The learning plane never writes to one either.",
        "A changed skill is a new version directory (for example `v2`) that is reviewed and pinned. No code path in the repo installs a promoted candidate into a pin (section 10).",
    ])

    # 5
    heading(doc, "5. Capture, review and adjudication", 1)
    para(doc, "Every step below is an append-only record. Corrections are raw material, not gold labels. Adjudication assigns the quality tier, "
              "and tenant consent controls what a correction may be used for. Consent values are `TENANT_TRAINING_ALLOWED` and "
              "`PLATFORM_ELEMENT_TRAINING_ALLOWED` (`storage/release_repository.py`), and `docs/learning-loop.md` describes consent as deciding "
              "whether a correction stays evaluation-only.")
    table(doc, ["Step", "What happens", "Endpoint (prefix in brackets)", "Status"], [
        ["Human review decision", "Reviewer decides the parked package at the review interrupt",
         "`POST /v1/packages/{run_id}/review-decision`", "IMPLEMENTED"],
        ["Learning evidence", "Correction or adjudication event with consent state, permission scope and provenance",
         "`POST /v1/packages/{run_id}/learning-evidence` (202)", "IMPLEMENTED"],
        ["Field occurrences", "Record each field occurrence for a run", "`POST` and `GET /v1/packages/{run_id}/field-occurrences`", "IMPLEMENTED"],
        ["Field decision", "CORRECT, or another decision, with reason and evidence; never overwritten",
         "`POST /v1/field-occurrences/{occurrence_id}/decisions`", "IMPLEMENTED"],
        ["Adjudication", "Admin assigns GOLD, REVIEWED, WEAK, EXCLUDED or CONFLICTED",
         "`POST /v1/field-decisions/{field_decision_id}/adjudications`", "IMPLEMENTED"],
        ["Label", "Created only for CORRECT with GOLD or REVIEWED; immutable; keeps lineage",
         "`POST /v1/field-adjudications/{adjudication_id}/labels`", "IMPLEMENTED"],
        ["Dataset snapshot", "Stores sorted label IDs and their SHA-256 digest; tenant-scoped",
         "`POST /v1/datasets`", "IMPLEMENTED"],
        ["Playground review", "Review a single occurrence from Studio; read the review context",
         "`POST /v1/playground/occurrences/{occurrence_id}/review`; `GET /v1/playground/runs/{run_id}/review-context`", "IMPLEMENTED"],
        ["Onboarding decision", "Approve or reject a proposed tenant document type",
         "`POST /v1/playground/runs/{run_id}/onboarding/decision`", "IMPLEMENTED (writes overlays, section 10)"],
    ], [1.25, 2.6, 2.3, 0.8])

    # 6
    heading(doc, "6. Golden baseline and dataset augmentation", 1)
    figure(doc, "04-dataset-augmentation.png", "4", "Golden baseline and append-only dataset augmentation.",
           "IMPLEMENTED for the flow and the release gate; five-set partition is PLANNED except training and sealed held-out")
    para(doc, "**Golden baseline.** Static fixtures under `fixtures/` and in the type packs are scored by the fixture scorer. They are a regression "
              "baseline. The rule is that they are not edited to make a test pass.")
    para(doc, "**Augmentation.** New labels come only from adjudicated corrections. Each change produces a new dataset ID with its own SHA-256 "
              "digest over the sorted label IDs. Existing datasets are not changed.")
    numbered(doc, [
        "A release pins its training dataset ID and held-out dataset ID. Pinned IDs are not changed when new datasets are created.",
        "At release creation, the code intersects the label IDs of the two sets. If they share any ID, the request is refused with HTTP 409 "
        "(`Held-out dataset overlaps the training dataset; it is not sealed`). This is a Python check in `ReleaseRepository.create()`, "
        "not a database constraint.",
        "A later INVALID_PIN check recomputes the snapshot digest on every routing call. A mismatch demotes the release (section 9).",
    ])
    para(doc, "**Five evaluation sets (PLANNED).** `docs/learning-loop.md` describes five roles: a training set, a sealed held-out set, a regression bank, "
              "a blind production audit and challenge sets. The code implements two of them: training, and a sealed held-out set whose suite ID must start with "
              "`held-out:`. The other three are planned.")

    # 7
    heading(doc, "7. Candidates and pattern memory", 1)
    bullets(doc, [
        "**Learning candidates** are drafts. Creating one requires GOLD adjudication on the evidence, `candidate_generation` permission in the evidence scope, "
        "and the consent rule for the candidate's level (section 4). Failure to meet a rule returns `CandidateIneligible`.",
        "**Pattern memory** aggregates corrections per pattern. A pattern proposal needs at least **5 samples** and a correction rate of at least **30%** "
        "(`MIN_PROPOSAL_SAMPLES = 5`, `MIN_CORRECTION_RATE = 0.3` in `storage/pattern_repository.py`). "
        "The earlier guide said 3 samples; that was wrong (section 13).",
        "**Candidates are not runnable.** A candidate or proposal becomes a release only through the evaluation and approval gates in section 8. "
        "Its existence does not change the worker.",
        "**No automatic fan-out.** One evidence event can support separate candidates at more than one level, but each candidate is created explicitly "
        "(`docs/learning-loop.md`).",
    ])

    # 8
    heading(doc, "8. Evaluation gates", 1)
    para(doc, "The gate runs on the server. The caller submits an evaluation ID, and the server computes the outcome from the stored metrics. "
              "The caller cannot assert an outcome.")
    table(doc, ["Check", "Rule in code", "Result if violated", "Status"], [
        ["Sealed suite", "The evaluation manifest's `suite_id` must start with `held-out:`", "INCONCLUSIVE", "IMPLEMENTED"],
        ["Critical escape", "`critical_escape.escaped` must be false, overall and for each document-type stratum", "FAIL", "IMPLEMENTED"],
        ["Downstream decision", "`downstream_decision_correct` must be true, overall and per stratum", "FAIL if false; INCONCLUSIVE if missing", "IMPLEMENTED"],
        ["Stratum size", "Each document type needs at least `IDP_HELDOUT_MIN_PER_TYPE` labels (default 3, minimum 1)", "INCONCLUSIVE", "IMPLEMENTED"],
        ["Calibration (model-backed releases only)", "Report with at least 50 samples, ECE at most 0.10, and at most 30 days old (`evaluation/calibration.py`)",
         "INCONCLUSIVE", "IMPLEMENTED"],
        ["Four-score scorecard", "Proposed in `docs/archive/scorecard-proposal.md`; not wired as a gate", "n/a", "PLANNED"],
    ], [1.5, 3.0, 1.4, 0.8])
    para(doc, "**Outcome and state.** PASS moves the release to EVALUATED. FAIL and INCONCLUSIVE both move it to INCONCLUSIVE. Evaluation is allowed "
              "only from DRAFT or INCONCLUSIVE. Approval reads the latest evaluation and requires PASS.")
    callout(doc, "Open governance risk: repeated evaluation",
            "Because FAIL moves a release to INCONCLUSIVE and INCONCLUSIVE allows another evaluation, an operator can run more evaluations until one passes. "
            "Approval counts the latest. Every evaluation is recorded, so the history is auditable. But nothing in the code stops retrying with a different "
            "held-out suite. The repo has no rule for a maximum number of evaluations per release or for suite pre-registration.", "FFF7ED", RGBColor(0xB4, 0x53, 0x09))

    # 9
    heading(doc, "9. Promotion, shadow, canary, rollback and demotion", 1)
    figure(doc, "05-release-lifecycle-and-demotion.png", "5", "Release lifecycle, shadow and canary, demotion and freeze.",
           "IMPLEMENTED as governance records; no runtime effect (section 10)")
    heading(doc, "9.1 State graph (exact TRANSITIONS table)", 2)
    para(doc, "From `src/idp_platform/storage/release_repository.py`. EVALUATED, INCONCLUSIVE and APPROVED can be reached only through their "
              "dedicated gated operations. The generic transition call accepts only SHADOW, CANARY, ACTIVE, ROLLED_BACK and DEMOTED.", size=9.5)
    table(doc, ["From state", "Allowed next states"], [
        ["DRAFT", "EVALUATED, INCONCLUSIVE, DEMOTED"],
        ["INCONCLUSIVE", "EVALUATED, INCONCLUSIVE, DEMOTED"],
        ["EVALUATED", "APPROVED, DEMOTED"],
        ["APPROVED", "SHADOW, ROLLED_BACK, DEMOTED"],
        ["SHADOW", "CANARY, ROLLED_BACK, DEMOTED"],
        ["CANARY", "ACTIVE, ROLLED_BACK, DEMOTED"],
        ["ACTIVE", "ROLLED_BACK, DEMOTED"],
        ["ROLLED_BACK", "none (terminal)"],
        ["DEMOTED", "none (terminal)"],
    ], [2.0, 4.7])
    heading(doc, "9.2 Gates on each move", 2)
    table(doc, ["Move", "Gate in code"], [
        ["DRAFT or INCONCLUSIVE → EVALUATED", "Held-out evaluation judged PASS on the server (section 8)"],
        ["EVALUATED → APPROVED", "Approver differs from the creator. Learning freeze is off. Candidate lineage has training consent. "
                                "The latest evaluation is PASS. The snapshot digest is stored in `release_approvals`."],
        ["APPROVED → SHADOW, SHADOW → CANARY, CANARY → ACTIVE", "Learning freeze is off. Approval exists. The latest evaluation is PASS. "
                                                                 "The recomputed snapshot digest equals the approved one."],
        ["Live state → ROLLED_BACK", "Explicit admin action. Terminal."],
        ["Any state → DEMOTED", "Via a tripwire or INVALID_PIN (below). A tripwire demotes only a release in APPROVED, SHADOW, CANARY or ACTIVE; "
                                "on an earlier state the event is recorded and the release is not demoted."],
    ], [2.3, 4.4])
    heading(doc, "9.3 Shadow and canary decisions", 2)
    bullets(doc, [
        "**Shadow** records a routing decision for each subject. `served = false` and `authority = NONE` always. Shadow does not compare against an incumbent "
        "in the code; it only records decisions. Side-by-side comparison is PLANNED.",
        "**Canary** computes `bucket = first 8 hex characters of SHA-256(release_id:subject_key) mod 100`. The decision is served only when the bucket is below "
        "`canary_percent`. The percent comes from the release's runtime config, defaults to 5, and is capped at 25. Authority is `BOUNDED`.",
        "A learning freeze turns canary decisions into `served = false`. Decisions are idempotent per release, subject and mode.",
    ])
    heading(doc, "9.4 Demotion and tripwire reason codes", 2)
    para(doc, "**INVALID_PIN** is the only reason code that fires by itself. If the recomputed snapshot digest differs from the approved one on a routing call, "
              "the release is demoted and the call returns `served = false`.")
    para(doc, "The other six codes are raised by posting to `POST /v1/releases/{release_id}/tripwires`. The repo has no detector that raises them. "
              "`docs/learning-loop.md` says demotion is automatic for these conditions, so the detectors are planned work. The meanings below come from that doc:")
    table(doc, ["Reason code", "Condition named in docs/learning-loop.md (mapping to code is ours)", "Detector in repo"], [
        ["CUSTODY_FAILURE", "Custody failure", "PLANNED"],
        ["PROVENANCE_FAILURE", "Provenance failure", "PLANNED"],
        ["INVALID_PIN", "Not named in the docs. Code: the recomputed snapshot digest differs from the approved one", "IMPLEMENTED (route call)"],
        ["CRITICAL_ESCAPE", "Prohibited critical false acceptance", "PLANNED"],
        ["IMMUTABLE_RULE_VIOLATION", "Immutable-rule violation", "PLANNED"],
        ["SAFETY_REGRESSION", "Statistically supported safety regression", "PLANNED"],
        ["OPERATIONAL_DEGRADATION", "Sustained operational deterioration", "PLANNED"],
    ], [1.9, 3.5, 1.3])
    heading(doc, "9.5 Rollback, freeze and approval", 2)
    bullets(doc, [
        "**Rollback** is an explicit admin move to ROLLED_BACK from APPROVED, SHADOW, CANARY or ACTIVE. It is terminal.",
        "**Learning freeze** (`POST /v1/learning-freeze`, read with `GET`) blocks approvals and serving transitions. Approved pins keep their state; the docs say approved runtime "
        "versions continue serving, which in code means only that the release records remain. Freeze has no effect on the worker (section 10).",
        "**Approval** is separation of duties only in the narrow sense: the approver's ID must differ from the creator's. There is no second-reviewer quorum.",
        "Demoted and rolled-back releases cannot be reused. A new release is needed.",
    ])

    # 10
    heading(doc, "10. What changes the runtime today", 1)
    para(doc, "This is the most important section for anyone deciding whether the learning loop affects production behavior. The table reflects what "
              "the code does on this branch.")
    figure(doc, "02-governed-learning-loop.png", "2", "Governed learning loop: runtime plane and learning plane, with the gap marked.",
           "IMPLEMENTED for the learning plane; the runtime-effect gap is GAP")
    table(doc, ["Learning output", "Read by the worker?", "Mechanism (verified)", "Status"], [
        ["Learning evidence, labels, dataset snapshots", "No", "No reader in `runtime/` or `providers/`", "GAP (by design: records only)"],
        ["Learning candidates", "No", "Draft only; no path to a pin", "GAP"],
        ["Pattern proposals", "No", "Proposals are stored; nothing applies them", "GAP"],
        ["Release states (APPROVED, SHADOW, CANARY, ACTIVE)", "No", "No runtime code reads the release tables (`releases`, `release_approvals`, `routing_decisions`). The graph's own `routing_decisions` field is unrelated model routing", "GAP"],
        ["Routing decisions (`served`)", "No", "No runtime code reads the `served` field", "GAP"],
        ["**Approved tenant document-type onboarding**", "**Yes**",
         "`onboarding/service.py` `decide_onboarding` activates type markers, and, for `draft_extract` status, cell and field regex; then "
         "`persist_current_overlays` writes `tenant_learning_overlays`. The worker runs `hydrate_tenant_overlays` (`runtime/worker.py`), and "
         "`runtime/intake_router.py` and `runtime/worker_intake_stages.py` read the overlay markers. Declarative extraction reads overlay field patterns "
         "(`fixtures/declarative.py`).",
         "IMPLEMENTED"],
        ["Closed-loop evaluation overlays (`scripts/run_continual_learning_eval.py`)", "No", "In-process `REGISTRY` only; not written to the database", "IMPLEMENTED (eval only)"],
    ], [1.8, 1.0, 2.9, 1.0])
    para(doc, "**What closing the gap would need** (not implemented; listed so the scope is clear):")
    bullets(doc, [
        "A versioned install path that writes an approved candidate as a new skill version or cell pin, with a reviewed change and a digest check.",
        "A runtime reader for the release state that selects the pinned version for a tenant or subject, with a rollback that switches back.",
        "Tests that show a promoted candidate changes the worker output on the fixture set, and that rollback restores it.",
    ])

    # 11
    heading(doc, "11. Closed-loop evaluation on the laptop", 1)
    para(doc, "`scripts/run_continual_learning_eval.py` runs `ContinualLearningLoop` on `samples/continual_learning/loop_corpus.json`. The corpus has 32 synthetic "
              "documents: 16 for training and 16 held out. Layouts are shared across the two splits and only values change. Headings sit outside the "
              "starting markers by design, so the baseline is weak on purpose.")
    table(doc, ["Iteration", "Document type accuracy", "Element field accuracy", "Markers promoted", "Field patterns promoted"], [
        ["0 (baseline)", "0.0% (0 of 16)", "9.1% (4 of 44)", "0", "0"],
        ["1", "100% (16 of 16)", "100% (44 of 44)", "15", "10"],
        ["2", "100% (16 of 16)", "100% (44 of 44)", "0", "0"],
    ], [1.2, 1.6, 1.6, 1.2, 1.1])
    figure(doc, "06-eval-harness-loop.png", "6", "Closed-loop evaluation on the synthetic corpus.",
           "IMPLEMENTED (synthetic corpus; measured)")
    bullets(doc, [
        "**Run:** `uv run python scripts/run_continual_learning_eval.py`. Exit code 0 when both type and element accuracy rise from the baseline. "
        "Verified on 2026-11-12.",
        "**Tests:** `uv run python -m unittest -q tests.test_continual_learning_loops` ran 5 tests, all OK, on 2026-11-12.",
        "**Read the result correctly.** The loop works mechanically: it captures errors, mines markers and patterns, activates them, and re-scores. "
        "This says nothing about accuracy on real documents. Iteration 2 mines nothing new, so the gain comes from iteration 1.",
    ])

    # 12
    heading(doc, "12. Code and API map", 1)
    heading(doc, "12.1 Code", 2)
    table(doc, ["Concern", "File"], [
        ["Release state machine, gates, freeze, tripwires, routing", "`src/idp_platform/storage/release_repository.py`"],
        ["Release HTTP surface (409 on gate denial, 404 on missing)", "`src/idp_platform/api/promotion.py`"],
        ["Learning evidence and candidates", "`src/idp_platform/storage/execution_repository.py`"],
        ["Field review and adjudication", "`src/idp_platform/storage/field_review_repository.py`"],
        ["Labels and dataset snapshots", "`src/idp_platform/storage/dataset_repository.py`"],
        ["Pattern memory and proposals", "`src/idp_platform/storage/pattern_repository.py`"],
        ["Calibration (ECE, sample size, age)", "`src/idp_platform/evaluation/calibration.py`"],
        ["Onboarding decision and overlays", "`src/idp_platform/onboarding/service.py`, `src/idp_platform/learning/tenant_overlays.py`, `src/idp_platform/storage/tenant_type_repository.py`"],
        ["Overlay registry (in process)", "`src/idp_platform/learning/overlays.py`"],
        ["Closed-loop evaluation", "`src/idp_platform/learning/loop.py`, `scripts/run_continual_learning_eval.py`"],
        ["Contracts: candidate kinds, consent states", "`src/idp_platform/contracts/learning.py`"],
        ["Runtime graph and worker", "`src/idp_platform/runtime/pipeline.py`, `src/idp_platform/runtime/worker.py`"],
        ["Tests", "`tests/test_continual_learning_loops.py`, `tests/acceptance/test_m5_learning_loop.py`, `tests/acceptance/test_m5_promotion.py`"],
    ], [2.6, 4.1])
    heading(doc, "12.2 API endpoints", 2)
    table(doc, ["Method and path", "Purpose"], [
        ["`POST /v1/packages/{run_id}/learning-evidence`", "Capture learning evidence (202, append-only)"],
        ["`POST /v1/learning-candidates`, `GET /v1/learning-candidates`", "Create or list candidate drafts"],
        ["`POST /v1/packages/{run_id}/field-occurrences`, `GET` same path", "Record or list field occurrences"],
        ["`POST /v1/field-occurrences/{occurrence_id}/decisions`", "Record a field decision"],
        ["`POST /v1/field-decisions/{field_decision_id}/adjudications`", "Adjudicate a decision"],
        ["`POST /v1/field-adjudications/{adjudication_id}/labels`", "Create a label (CORRECT with GOLD or REVIEWED only)"],
        ["`POST /v1/datasets`", "Create a dataset snapshot"],
        ["`POST /v1/calibrations`", "Record a calibration report (server computes ECE)"],
        ["`POST /v1/releases`, `GET /v1/releases`, `GET /v1/releases/{release_id}`", "Create a release; list; read"],
        ["`POST /v1/releases/{release_id}/evaluations`", "Judge a held-out evaluation (server-side outcome)"],
        ["`POST /v1/releases/{release_id}/approval`", "Approve an evaluated release"],
        ["`POST /v1/releases/{release_id}/transitions`", "Generic move: SHADOW, CANARY, ACTIVE, ROLLED_BACK, DEMOTED"],
        ["`POST /v1/releases/{release_id}/route`", "Routing decision for a subject (shadow or canary only)"],
        ["`POST /v1/releases/{release_id}/tripwires`", "Record a tripwire"],
        ["`GET /v1/releases/{release_id}/monitoring`", "Decision counts and tripwire list"],
        ["`POST /v1/learning-freeze`, `GET /v1/learning-freeze`", "Set or read the learning freeze"],
        ["`POST /v1/playground/patterns/aggregate`, `GET /v1/playground/patterns`", "Aggregate and list pattern memory"],
        ["`POST /v1/playground/patterns/{snapshot_id}/proposals`, `GET /v1/playground/pattern-proposals`", "Propose from a pattern; list proposals"],
        ["`GET /v1/playground/onboarding-proposals`, `POST /v1/playground/runs/{run_id}/onboarding/decision`", "List onboarding proposals; decide one"],
        ["`GET /v1/audit/export`, `GET /metrics`", "Hash-chained audit export; Prometheus metrics"],
    ], [3.4, 3.3])

    # 13
    heading(doc, "13. Corrections to the earlier Word guide", 1)
    para(doc, "The earlier guide (`docs/IDP_Continual_Learning_Harness_Guide.docx`, and its markdown mirror) was incomplete and had errors. "
              "This guide replaces it. The earlier files have been removed from the branch.")
    table(doc, ["Earlier claim", "What the code and docs say", "Where fixed"], [
        ["Pattern proposals need 3 samples", "5 samples and a 30% correction rate", "Section 7"],
        ["Short SKILL.md summaries were written from memory", "Summaries are now taken from the files themselves", "Sections 4.1 and 4.2"],
        ["Tripwire reason codes described without a source", "Meanings are from `docs/learning-loop.md`; detectors are planned", "Section 9.4"],
        ["Five evaluation sets presented as current", "Only training and sealed held-out are implemented", "Section 6"],
        ["Drive figures presented as current state", "Labeled DESIGN REFERENCE; differences noted", "Sections 3 and 4"],
        ["Held-out disjointness described as a database check", "Python set intersection in `ReleaseRepository.create()`", "Section 6"],
        ["Promotion implied runtime change", "Verified: no runtime reader of release state; only onboarding overlays reach the worker", "Section 10"],
        ["Shadow described as side-by-side comparison", "Shadow records decisions with no authority; no incumbent comparison in code", "Section 9.3"],
        ["Tripwires described as automatically raised", "Only INVALID_PIN fires by itself", "Section 9.4"],
        ["Missing: system context, sequence, eval loop, code and API map, gaps", "Added", "Sections 2, 3, 11, 12, 14"],
    ], [2.2, 3.1, 1.4])

    # 14
    heading(doc, "14. Status and open gaps", 1)
    table(doc, ["Item", "Status", "Note"], [
        ["Evidence capture, field review, adjudication, labels", "IMPLEMENTED", "Append-only; API in section 12.2"],
        ["Dataset snapshots with SHA-256 label digests", "IMPLEMENTED", "New dataset ID per change"],
        ["Learning candidates (three kinds)", "IMPLEMENTED (drafts)", "Element and cell candidates are not produced by the loop"],
        ["Pattern memory and proposals", "IMPLEMENTED", "5 samples, 30%"],
        ["Release records with gates (create, evaluate, approve)", "IMPLEMENTED", "Governance records"],
        ["Held-out evaluation judged on the server", "IMPLEMENTED", "Repeated evaluation risk (section 8)"],
        ["Calibration gate for model-backed releases", "IMPLEMENTED", "Limits 50 / 0.10 / 30 days"],
        ["Shadow and canary decision records", "IMPLEMENTED (records only)", "No incumbent comparison"],
        ["INVALID_PIN automatic demotion", "IMPLEMENTED", "On routing calls"],
        ["Other six tripwire codes raised automatically", "PLANNED", "Posted by a caller today"],
        ["Learning freeze", "IMPLEMENTED", "No effect on the worker"],
        ["Tenant onboarding overlays reach the worker", "IMPLEMENTED", "The one learning path that changes runtime"],
        ["Release or candidate changes worker output", "GAP", "Section 10"],
        ["Candidate installs a new skill version or pin", "GAP", "No code path"],
        ["Five separate evaluation sets", "PLANNED", "Two implemented"],
        ["Blind production audit sampling", "PLANNED", "Described in docs"],
        ["Monthly fine-tuning loop and model candidates", "PLANNED", "Design reference DR-6"],
        ["Four-score scorecard as a gate", "PLANNED", "Proposal in `docs/archive/scorecard-proposal.md`"],
        ["Shadow comparison against the incumbent", "PLANNED", "Shadow only records"],
        ["Repeated-evaluation guard", "OPEN RISK", "Section 8"],
        ["Per-release monitoring metrics", "PARTIAL", "Decision counts and tripwire list only"],
        ["Audit export hash chain", "IMPLEMENTED (per docs)", "`docs/m5-evaluation-gates-promotion-ops.md`; not re-run for this guide"],
        ["Strict acceptance suite", "Reported earlier", "`verify_build_complete --full` 49/49 on `main` earlier in this engagement; not re-run for this guide"],
    ], [2.6, 1.6, 2.5])
    figure(doc, "drive-fig06-two-learning-loops.png", "DR-6", "Two learning loops: a fast loop of files and memory, and a periodic fine-tuning loop (Drive figure 6). "
           "Design reference. Its fine-tune loop, monthly window and 1/5/25/50/100% canary steps are not in the repo; the repo's canary cap is 25%.",
           "DESIGN REFERENCE", 6.5)

    # 14 continued: worked examples
    heading(doc, "14.1 Worked examples in the design set", 2)
    para(doc, "These two figures are synthetic worked examples from the Drive presentation set. They illustrate the intended governance behavior. "
              "They have not been checked against repo fixtures.")
    figure(doc, "drive-fig14-walkthrough-governance.png", "DR-14", "Worked example 1: a rule fires, a human decides, and the feedback is classified (Drive figure 14).",
           "DESIGN REFERENCE (synthetic example)", 6.5)
    figure(doc, "drive-fig15-walkthrough-failure.png", "DR-15", "Worked example 2: the failure path (Drive figure 15).",
           "DESIGN REFERENCE (synthetic example)", 6.5)
    figure(doc, "drive-fig12-state-and-memory.png", "DR-12", "State and memory design (Drive figure 12). The design names AlloyDB and BigQuery; the repo uses PostgreSQL 17.",
           "DESIGN REFERENCE", 6.5)

    # 15
    heading(doc, "15. Reference links", 1)
    heading(doc, "15.1 Repository (branch " + BRANCH + ")", 2)
    table(doc, ["Item", "Link"], [
        ["Pull request with this guide and Mac setup", f"[PR #40]({PR_URL})"],
        ["Learning loop design", f"[`docs/learning-loop.md`]({BLOB}/docs/learning-loop.md)"],
        ["M4 review, labels, candidates, OIDC", f"[`docs/m4-adjudication-flywheel-candidates.md`]({BLOB}/docs/m4-adjudication-flywheel-candidates.md)"],
        ["M5 evaluation, promotion, playground, ops", f"[`docs/m5-evaluation-gates-promotion-ops.md`]({BLOB}/docs/m5-evaluation-gates-promotion-ops.md)"],
        ["Standing contracts (Drive extract)", f"[`docs/standing-contracts.md`]({BLOB}/docs/standing-contracts.md)"],
        ["Drive → GitHub derived map", f"[`docs/drive-derived.md`]({BLOB}/docs/drive-derived.md)"],
        ["Four-score evaluation grouping", f"[`docs/evaluation-scorecard.md`]({BLOB}/docs/evaluation-scorecard.md)"],
        ["Document type taxonomy", f"[`docs/document-type-taxonomy.md`]({BLOB}/docs/document-type-taxonomy.md)"],
        ["Rule catalog and discrepancy engine", f"[`docs/rule-catalog-and-discrepancy-engine.md`]({BLOB}/docs/rule-catalog-and-discrepancy-engine.md)"],
        ["Model reasoning allocation (development)", f"[`docs/model-reasoning-allocation.md`]({BLOB}/docs/model-reasoning-allocation.md)"],
        ["Multi-editor development protocol", f"[`docs/multi-editor-development.md`]({BLOB}/docs/multi-editor-development.md)"],
        ["Handoff for development agents", f"[`CURSOR_HANDOFF.md`]({BLOB}/CURSOR_HANDOFF.md)"],
        ["Evaluation corpus README", f"[`samples/continual_learning/README.md`]({BLOB}/samples/continual_learning/README.md)"],
        ["Release state machine", f"[`src/idp_platform/storage/release_repository.py`]({BLOB}/src/idp_platform/storage/release_repository.py)"],
        ["Release API", f"[`src/idp_platform/api/promotion.py`]({BLOB}/src/idp_platform/api/promotion.py)"],
        ["Closed-loop evaluation", f"[`src/idp_platform/learning/loop.py`]({BLOB}/src/idp_platform/learning/loop.py)"],
        ["Tenant overlays", f"[`src/idp_platform/learning/tenant_overlays.py`]({BLOB}/src/idp_platform/learning/tenant_overlays.py)"],
    ], [2.6, 4.1])
    heading(doc, "15.2 Google Drive", 2)
    table(doc, ["Item", "Link"], [[k, f"[Open]({v})"] for k, v in DRIVE_FOLDERS.items()], [2.6, 4.1])
    para(doc, "The Google Doc created earlier in this engagement, [text-only version](https://docs.google.com/document/d/1u5YjtW_68abVa06mUp3vVld2r-mHtzbRqcGk_ZhqWD4/edit), "
              "reflects the earlier, incorrect draft. Replace it with this guide's text or delete it. That is a decision for the owner, and nothing has been changed in Drive yet. "
              "The guide is a .docx file and cannot be uploaded through the Drive connector used here; it is delivered in the repository through PR #40.",
         size=9.5)

    # 16
    heading(doc, "16. Glossary and figure index", 1)
    table(doc, ["Term", "Meaning"], [
        ["Adjudication", "An admin's quality tier for a field decision: GOLD, REVIEWED, WEAK, EXCLUDED or CONFLICTED"],
        ["Candidate", "A draft proposal to change a learned artifact at one of three levels. Not runnable."],
        ["Canary", "Bounded serving: a deterministic hash bucket below a percent cap (max 25)"],
        ["Demotion", "Terminal move to DEMOTED, by a tripwire or INVALID_PIN"],
        ["Dataset snapshot", "A set of label IDs with a SHA-256 digest; new snapshot per change"],
        ["Freeze", "Learning freeze: blocks approvals and serving transitions"],
        ["Held-out", "The sealed evaluation set; suite ID starts with `held-out:`"],
        ["INVALID_PIN", "Recomputed snapshot digest differs from the approved one"],
        ["Overlay", "Tenant-scoped markers and patterns loaded into the worker's classification and extraction"],
        ["Pin", "A pinned version of a skill file, cell or type pack that a run records by digest"],
        ["Release", "A record that pins a candidate, datasets and runtime config; carries state and decisions"],
        ["Shadow", "Recorded decisions with no authority (`served = false`)"],
        ["Tripwire", "A reason code that demotes a live release"],
    ], [1.5, 5.2])
    table(doc, ["Figure", "File", "Source", "Status"], [
        ["1", "01-system-context.png", "Repo code and docs, verified", "IMPLEMENTED (labeled)"],
        ["2", "02-governed-learning-loop.png", "Repo code; gap verified by search", "IMPLEMENTED; GAP marked"],
        ["3", "03-document-sequence.png", "Repo code paths", "IMPLEMENTED; step 13 GAP"],
        ["4", "04-dataset-augmentation.png", "`dataset_repository.py`, `release_repository.py`, `docs/learning-loop.md`", "Mixed; labeled"],
        ["5", "05-release-lifecycle-and-demotion.png", "`release_repository.py` TRANSITIONS and gates", "IMPLEMENTED; labeled"],
        ["6", "06-eval-harness-loop.png", "`scripts/run_continual_learning_eval.py` output, 2026-11-12", "MEASURED (synthetic)"],
        ["DR-3", "drive-fig03-runtime-data-flow.png", "Drive set, figure 3", "DESIGN REFERENCE"],
        ["DR-5", "drive-fig05-knowledge-matrix.png", "Drive set, figure 5", "DESIGN REFERENCE"],
        ["DR-6", "drive-fig06-two-learning-loops.png", "Drive set, figure 6", "DESIGN REFERENCE"],
        ["DR-10", "drive-fig10-package-graph.png", "Drive set, figure 10", "DESIGN REFERENCE"],
        ["DR-12", "drive-fig12-state-and-memory.png", "Drive set, figure 12", "DESIGN REFERENCE"],
        ["DR-14", "drive-fig14-walkthrough-governance.png", "Drive set, figure 14", "DESIGN REFERENCE (synthetic example)"],
        ["DR-15", "drive-fig15-walkthrough-failure.png", "Drive set, figure 15", "DESIGN REFERENCE (synthetic example)"],
    ], [0.6, 2.4, 2.4, 1.3])
    para(doc, "Figures 1–6 are drawn by `scripts/render_cl_figures.py`. Rebuild this document with `scripts/build_cl_master_docx.py`. "
              "Both scripts are in the repository.", size=9.5)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    return OUT


def main() -> None:
    out = build()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    shutil.copy(out, ARTIFACTS / out.name)
    print(out)


if __name__ == "__main__":
    main()
