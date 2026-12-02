# Iron Mountain InSight® DXP — Complete 2027 IDP & HITL Context Transfer for Cursor

> **Purpose of This Document:** Complete, self-contained product, architectural, and engineering context transfer from the Gemini planning & prototyping thread into **Cursor**. Save this file as `.cursor/rules/idp-2027-context.md` or `@CURSOR_CONTEXT_HANDOFF.md` in Cursor Composer/Agent to continue building out the remaining PRDs, Jira stories, backend FastAPI/PostgreSQL/Apache Age services, React Designer/Runtime UI components, and evaluation harnesses with zero context loss.

---

## 1. Organizational Context & Portfolio Transition
- **Role & Ownership:** Product Manager taking over the **Intelligent Document Processing (IDP) & Human-in-the-Loop (HITL)** portfolio on **Iron Mountain InSight® DXP** following Smith's transition out of the company, reporting to **Geoffrey** (Manager), alongside leadership stakeholders **Goli** and **Jiji**, and core engineering/delivery leads **Sudhir**, **Vineeth**, **Vamsi**, **Balaji**, **Praneeth**, **Mukesh**, **Suresh**, **Sankar**, **Aniket**, **Kathir**, **Anjali**, **Rajesh**, and **Amudha**.
- **Release Train Alignment:**
  - **DXP 2.2 (Spring 2026) -> DXP 2.3 (Fall / Q4 2026):** Current baseline & active spillover items (`DXP-29589` Standalone AI Processor, `DXP-36610`/`DXP-36772` Redaction Hardening, Markdown Pre-Processing, KLEAR Data Studio integration, HITL Agent Learning, Mulesoft integration, Cross-Doc Case Cross-Reference).
  - **DXP 2.4 (Q1 2027 — Jan/Feb '27):** Phase 1 core foundation (Standalone Processor, Deployment Toolkit v1, 10k batches/hr SLA, Stateless Passthrough + HMAC webhooks, IDP Studio v1, Hosted MCP v1, Trade Finance Gold Set + Lean 12-rule UCP 600 v1.4.2 pack, Docling-extended parse + semantic chunking, US/EU Decision-Model split/classify, Eval Harness v1, Operational Trust Package 1-yr pin, and EPIC-3.3 V3 5-Bucket Cross-Doc API + `<400ms` dirty-node delta reruns).
  - **DXP 3.0 (Q2 2027 — Apr–Jun '27):** Phase 2 scale & learning (VPC/ZDR packaging, SAP/SF/ServiceNow & Databricks/Snowflake sinks, SI Partner Sandbox & GCP/AWS Marketplace private-offer metering, Zero-Shot Auto-Schema + Schema-Optimizer MCP, Page-Complexity Router + Fireworks SLM fine-tuning, Consent Learning Loop promotion, Verified Structural Redaction Recall, Semantic Clause Engine + Apache Age Fraud Graph, Blind Forensic Partner Bake-Off).
  - **H2 2027 (TBD):** Shadow-to-outcome pricing commercialization & multi-vertical expansion.

---

## 2. Core Strategic Thesis, Hard Dependency Ordering & Non-Negotiables

### 2.1 North-Star Thesis
Shift InSight IDP from a raw extraction feature into **Measured, Auditable Exception Management**:
- **Vision:** Every document in a designated class leaves InSight IDP with a measured **Exception Rate at the Delivered-Accuracy Target**, an immutable SHA-256 audit trail, and a predictable **cost per accepted page** (`$0.24 -> $0.085` target).
- **Hard Dependency Ordering (`Baseline -> Measure -> Learn -> Price -> Scale`):**
  1. **Accuracy Definitions First:** Lock *Exception Rate at Delivered-Accuracy Target* and the *Claims Register* before making any external accuracy claim.
  2. **Baseline Before SLA or Price:** Capture Q1 2027 Trade Finance baseline (`50+` gold packets) before quoting exception SLAs or outcome pricing.
  3. **Harness Before Model/Rule Swaps:** No Fireworks SLM fine-tune, Schema-Optimizer prompt update, or Active Learning rule proposal (`PROP-105`) reaches production without passing `Eval Harness v1` with zero historical regressions.
  4. **Consent & Terms Before Scale:** Tenant consent verification precedes correction-loop clustering; SI partner payment terms precede broad SI recruitment.

### 2.2 Locked Architectural Non-Negotiables (Enforce in All Code & PRDs)
1. **ZERO Composite Percentage Scoring (`ZERO_COMPOSITE_PERCENTAGE_NON_COMPENSATORY_GATES`):**
   - **Never** compute or display a blended percentage quality score (e.g., `84.5%` or `92% STP gate`).
   - Every cross-document analysis returns **4 explicit non-compensatory dispositions** (`STP_READY`, `ACTION_REQUIRED`, `ESCALATED_FRAUD_HOLD`, `PARTIAL_ENGINE_DEGRADED`) across **5 explicit output buckets**:
     1. `errors_and_discrepancies[]` (with `severity: WARNING | BLOCKER` and `cascaded_from[]` root-cause lineage)
     2. `auto_corrections[]` (with `preserve_original: true` and `reversible: true`)
     3. `recommendations[]` (actionable next steps mapped to `target_finding_id`)
     4. `fraud_and_risk_signals[]` (`FRAUD_CRITICAL` forces `ESCALATED_FRAUD_HOLD`)
     5. `proactive_insights[]` (non-blocking historical/semantic intelligence)
2. **Sovereign US/EU Open Weights Only (`US_EU_OPEN_WEIGHTS_ONLY`):**
   - Permitted model families: **IBM Granite, Google Gemma, Meta Llama, Mistral, ModernBERT** (plus Docling-extended layout parsing).
   - **Strictly prohibited:** Any Chinese-origin base weights (e.g., Qwen, DeepSeek, InternVL, PaddleOCR) and any Reducto POC.
3. **Portfolio & GTM Discipline:**
   - **Flagship Vertical:** **Trade Finance (UCP 600 / ISBP)** — objective international banking rules, open competitive wedge, pairs with Iron Mountain Trade Finance agents on Google Agent Marketplace.
   - **Lightweight GTM Validation Test:** **Federal Tax (IRS 1040/W-2)** (`4 PD` test; leverages `51M` returns/yr & `60% -> 91%` STP on `10k`-doc run baseline).
   - **Parked:** **Commercial Lending** is explicitly parked in 2027.
   - **Public PLG Excluded:** No self-serve Stripe billing in 2027; external onboarding uses gated **GCP / AWS Marketplace Private Offers** and **SI Partner Sandboxes** (`<15 min` Time-to-First-Call, direct file upload with no `gs://` workaround).
   - **Delivery Split:** Platform FDEs (`2` engineers with Rajesh) execute medium-sized US deployments (starting with **Sedgwick**) to harden `Deployment Toolkit v1`, while APAC/EMEA/LATAM regional delivery teams lead large multi-country rollouts.
   - **Forensics Gating:** No native pixel-forensics R&D; **Iron Verify** is excluded (separate AMPlify media provenance product); third-party partners (**Resistant AI / Inscribe / Socure**) are gated behind a blind prevalence-calibrated bake-off (`1%` fraud prevalence) in DXP 3.0.

---

## 3. Complete Reconciled 2027 Backlog (3 Pillars · 14 Epics · 55 Stories · 696 PD)

### Pillar 01: Adoption & Distribution (core EPIC-1.1–1.3 + **1.4 internal adoption** S30–S49)
- **EPIC-1.1: Deployment Toolkit & Scale (88 PD)** — *Win Gate: 2nd deployment effort drops >=50% + >=1 SI partner delivers on toolkit*
  - `S01` (20 PD, 2.4, Vamsi): Standalone AI Processor Application (`DXP-29589` spillover; runs stateless REST/batch without DXP ECM repo).
  - `S02` (15 PD, 2.4, Platform/DevOps): Deployment Toolkit v1 (SHA-256 versioned tenant bundles, KL-divergence drift detection, `<5s` rollback).
  - `S03` (20 PD, 2.4–3.0, Rajesh/Amudha/FDE): 2 internal deployments on Toolkit (Sedgwick US FDE + 1 internal; regional delivery alignment).
  - `S04` (15 PD, 2.4, Balaji/Perf): Throughput & packet hardening (`10,000 batches/hr` within 1-hr SLA with logged p95 + `25,000-page` single-call packet limit).
  - `S05` (18 PD, 3.0, Cloud/Security): Customer VPC packaging (Helm/Terraform) & Zero Data Retention (`X-DXP-ZDR=true`).
- **EPIC-1.2: Integration Surface & DXP Contracts (38 PD)** — *Win Gate: Zero custom code for ERP/CRM/Lakehouse & HMAC webhooks*
  - `S06` (6 PD, 2.4, Balaji): Content Processing Mulesoft Integration (2.3 spillover).
  - `S07` (14 PD, 2.4, Connector Team): Stateless Passthrough Endpoint + HMAC-SHA256 async webhooks (`idp.job.completed`, `idp.case.discrepancy_blocked`, `idp.case.reevaluated`) & S3/GCS/Azure sinks.
  - `S08` (18 PD, 3.0, Connectors/Data Eng): Pre-built SAP, Salesforce, ServiceNow connectors, Databricks/Snowflake sinks & read-only metadata contracts with DXP Discover (ROT/Sensitivity) and Policy Center (`90K` citations).
- **EPIC-1.3: Developer, Agent & SI Surface (58 PD)** — *Win Gate: SI sandbox (<15m TTFC) & Marketplace private-offer metering live*
  - `S09` (18 PD, 2.4, Studio/DevRel): IDP Studio v1, scoped API keys, direct file upload (no `gs://` workaround), OpenAPI 3.1 docs & Python/TS SDKs.
  - `S10` (12 PD, 2.4, Agentic Platform): Hosted IDP MCP Server v1 (`parse`, `split`, `extract`, `cross_doc_analyze`, `apply_case_delta_event`).
  - `S11` (16 PD, 3.0, Alliances/FinOps): SI Partner Sandbox, Certification Kit & GCP/AWS Marketplace private-offer metering.
  - `S12` (12 PD, 3.0, Agentic/AI Designer): Zero-Shot Auto-Schema Generator & regression-gated Schema-Optimization Agent / MCP.

### Pillar 02: Intellectual Property & Vertical Flagship (135 PD across 10 Stories)
- **EPIC-2.1: Flagship Vertical — Trade Finance + Tax GTM Test (46 PD)** — *Win Gate: TF pilot exception drop vs Q1 baseline + 90d shadow pricing*
  - `S13` (12 PD, 2.4, Solutions/Vertical PM): Trade Finance Gold Set (`50+` annotated LC, Invoice, B/L, Packing List, Insurance packets) & Q1 baseline.
  - `S14` (16 PD, 2.4, TF Vertical PM): Lean 12-rule UCP 600 v1.4.2 pack & PostgreSQL KLEAR lookup tables (`klear_incoterms_2020`, `klear_unit_conversions`, UNLOCODE).
  - `S15` (14 PD, 3.0, FinOps/TF PM): 90-day Trade Finance shadow pricing & unit-economics telemetry (`$0.24 -> $0.085/accepted page`).
  - `S16` (4 PD, 3.0, Solutions PM): Lightweight Federal Tax GTM validation test (`51M` returns/yr baseline; Commercial Lending parked).
- **EPIC-2.2: Unified Parse, Semantic Chunking & Decision Routing (58 PD)** — *Win Gate: Unified parse, chunking & US/EU decision-model routing locked*
  - `S17` (16 PD, 2.4, Mukesh/Core AI): Docling-extended unified parse bake-off & layout/markdown pre-processing (2.3 spillover; no Reducto POC).
  - `S18` (14 PD, 2.4, Vineeth/Mukesh): Layout-aware semantic chunking & word/cell BBox grounding API.
  - `S19` (14 PD, 2.4, Kathir/Anjali): US/EU Decision-Model split & classify (`ModernBERT` / `Granite` / `Florence-2`, `<= $0.40/1k pages`).
  - `S20` (14 PD, 3.0, Vineeth/Sudhir): Page-complexity router & harness-gated Fireworks SLM fine-tuning (`Gemma E4B` / `Llama` / `Mistral`).
- **EPIC-2.3: Consent-Governed Correction & Learning Loop (31 PD)** — *Win Gate: Consecutive-month exception drop via harness-gated HITL rules*
  - `S21` (15 PD, 2.4, Aniket, *In Progress*): Consent-verified correction event capture & PostgreSQL/graph clustering (`PROP-105` pipeline).
  - `S22` (16 PD, 3.0, Aniket/MLOps): Supervised rule/alias promotion with Eval Harness canary gate & 1-click rollback.

### Pillar 03: Verifiable Trust, Measurement Spine & EPIC-3.3 Cross-Doc API (190 PD across 13 Stories)
- **EPIC-3.1: Measurement Spine — Eval Harness, Claims Register & Parity Scorecard (42 PD)**
  - `S23` (20 PD, 2.4): Engine-Agnostic Eval Harness v1 (omission vs fabrication, calibration/abstention, risk-coverage, consistency, regression).
  - `S24` (12 PD, 2.4–3.0): Ground-Truth Dispute Triage (`GT wrong` / `model wrong` / `schema ambiguous`) + Blind US/EU LLM Judge.
  - `S25` (10 PD, 2.4): Claims Register, Engine-Agnostic Calibration/Canary upgrade & Quarterly Competitive Parity Scorecard (`[Measured by Us]`).
- **EPIC-3.2: Operational Trust Package & Verified Redaction (26 PD)**
  - `S26` (14 PD, 2.4): Operational Trust Package v1 (1-yr version pinning, SHA-256 audit hash, word/cell BBoxes & signature/stamp/checkbox ontology).
  - `S27` (12 PD, 3.0, Suresh/Sankar, *In Progress*): Verified Structural & Visual Redaction Recall upgrade (pixels + PDF text layer + metadata purge).
- **EPIC-3.3 (V3): Non-Blocking Cross-Document Analysis API, Hybrid Context Engine & Forensics (122 PD)**
  - `S28-1` (14 PD, 2.4, API/Platform): Non-Blocking Cross-Doc API (`POST /v1/idp/cross-doc/analyze`, Taxonomy & Non-Taxonomy modes, 5-Bucket output, Zero Composite %).
  - `S28-2` (14 PD, 2.4, Sudhir/Core Eng): Independent Metadata/Manifest Engine (`<=150ms`) & Pre-Check Hygiene Gate (`cascaded_from` tagging).
  - `S28-3` (18 PD, 2.4, Vineeth/Core Eng): Structured N-Way Header & Row-by-Row Line-Item Matching Engine (`<=500ms`, PostgreSQL `PG_TRGM` `<50ms` + `KLEAR` unit conversions).
  - `S28-4` (12 PD, 3.0, Core AI): Unstructured Semantic Clause Consistency & Claused Transport Contradiction Engine (`<=3,000ms`, `pgVector` + US/EU Judge; toggleable off in `fast_deterministic`).
  - `S28-5` (18 PD, 2.4–3.0, Graph/AI): Apache Age Tenant Knowledge Graph (`<=1,500ms`) for canonical SKU/person alias resolution (`:ALIAS_OF`, `:SAME_PERSON_AS`) & double-financing fraud screening (`:FINANCED_IN`, `:SHARES_IBAN`).
  - `S28-6` (16 PD, 2.4, Praneeth/Platform): Reactive Dirty-Node Delta Rerun Orchestrator (`PATCH /v1/idp/cases/{id}/events`, `<400ms` SLA, `If-Match` HTTP `409` optimistic locking, `Idempotency-Key`) & `POST /v1/idp/cross-doc/feedback`.
  - `S28-7` (20 PD, 2.4–3.0, UI/Full-Stack): DXP Designer Rule/Learning Studio (`UI_01`, `UI_05`) & DXP Runtime 5-Bucket Dual-BBox HITL Workspace (`UI_02`–`UI_04`).
  - `S29` (10 PD, 3.0, Trust/Solutions): Blind Prevalence-Calibrated Forensic Partner Bake-Off (Resistant AI / Inscribe / Socure; Iron Verify excluded).

### 1.4 Internal adoption & large internal programs (S30–S49 · EPIC-1.4–1.8)

> **Reframed 2026-12-02:** Former Pillar 04 stories roll under **Pillar 01** so regional leads and large internal programs (SCB, Wells Fargo, Insignia, Sedgwick, APAC/LATAM) can use **DXP as IDP** without custom one-offs. Two *new* flagship deployments remain on **`S03`** / **`S05`**; **existing** customer commitments surface as prioritized platform gaps in this epic set. Full tables: `docs/internal-adoption-backlog.md`.

- **EPIC-1.4 (multi-tenant & ops):** Conductor UI for support (`S30`), capacity calculator (`S31` PD TBD), uploader throttling visibility (`S32`), tenant throughput dashboard (`S33`). **Overlap:** **`S03`**, **`S05`**.
- **EPIC-1.5 (IPA triggers):** Custom context states (`S34`), field-scoped metadata triggers for SCB/Insignia (`S35`), doc-type filters (`S36`), HAL wait-task platform node in 2.3.p2 (`S37`). **Overlap:** **`S21`**.
- **EPIC-1.6 (RFP document automation):** 2.3 custom eForms (`S38` ~2 sprints), HTML→DOCX (`S39`), LLM flow diagram embed (`S40`), Appraise inline DOCX (**contracting**, `S41`).
- **EPIC-1.7 (LATAM HITL extensibility — Pravin):** Table columns, validations, bbox disable, exceptions-only view, admin/labeler, configurable extract/split (`S42`–`S47`). **Overlap:** **`S28-7`**.
- **EPIC-1.8 (2.4 customer commitments):** Wells Fargo HITL/SLM (`S48` PD TBD), SCB OpenDecision/JEv + Insignia **DXP-36610/DXP-36772** + Sedgwick platform IDP (`S49` PD TBD). **Overlap:** **`S27`**, Sedgwick **`S03`** (Rajesh/**Amudha**/FDE).

**Stakeholder priority:** **Paras Bansal**, **Ajay**, **Rajesh**, **Anand**, **Pravin Jesudas**, **Amudha** (see `preferences.md`).

---

## 4. Technical Architecture Reference (EPIC-3.3 & Trade Finance Flagship)

### 4.1 Lean 12-Rule Parameterized Rulebook (`rulebook_trade_finance_ucp600_v1.4.2.json`)
- **Layer 1 — Horizontal Core (3 Rules):**
  - `CORE-HYG-01`: Calibrated OCR confidence gate (`< 0.85` emits `WARNING` + tags downstream findings with `cascaded_from`).
  - `CORE-MATH-01`: Intra-document line-item sum vs header total (`<= 0.01`).
  - `CORE-NORM-01`: Data-driven `KLEAR` normalization (`C.I.F. -> CIF`, `17/11/2026 -> 2026-11-17`, `SGSIN -> Jurong Port, SG`, `MT -> KG`) emitted as reversible `auto_corrections[]`.
- **Layer 2 — Trade Finance UCP 600 Sector Pack (7 Rules):**
  - `RULE-MF-01`: Conditional manifest & CIF/CIP Marine Insurance `>= 110%` invoice value (`UCP 600 Art. 28`).
  - `RULE-TF-01`: Shipped-on-board `<=` latest shipment date, presentation `<=` expiry, and `<= 21 days` window (`UCP 600 Art. 6(d) & 14(c)`).
  - `RULE-TF-02`: Invoice total `<=` LC credit cap & currency equality (`UCP 600 Art. 18(b)`).
  - `RULE-TF-03`: 3-way gross weight sync across Commercial Invoice, Bill of Lading, and Packing List (`UCP 600 Art. 14(d) & Art. 30`, parameterized by `bulk_commodity_weight_tolerance_pct`).
  - `RULE-LI-01`: Row-by-row Commercial Invoice `<->` Packing List / PO line-item alignment via `PG_TRGM` (`>= 0.88`) + Apache Age `:ALIAS_OF` + `KLEAR` unit conversions.
  - `RULE-SM-05`: LC goods description vs B/L cargo description semantic equivalence (`cos_sim >= 0.90`, `UCP 600 Art. 14(e)`).
  - `RULE-SM-06`: Clean on Board transport check (`UCP 600 Art. 27` — detects claused/damaged packaging remarks).
- **Layer 3 — Apache Age Graph Cypher Templates (2 Rules):**
  - `RULE-KG-04`: Fraud screening (`:FINANCED_IN` container double-financing, `:SHARES_IBAN` applicant/beneficiary collusion, shell entity `< 60 days`).
  - `RULE-KG-05`: Non-blocking proactive insights (exporter 90-day variance history, 6-month SKU price drift).

### 4.2 Six Verified Hero Cases & Stage-Setting Cross-Domain Cases
1. **`#TF-2026-7721` (Clean STP):** `STP_READY` (`740ms`), auto-normalizes date & `250,000 KG -> 250 MT`.
2. **`#TF-2026-8841` (Weight Discrepancy & `142ms` Delta Rerun):** `v1` blocks on `INV-992` `18,200 KG != BL-441` `18,450 KG` (`+250 KG / +1.37%`). `PATCH /events` with `INV-992-REV2` (`18,450 KG`) recalculates **only** `RULE-TF-03` in `142ms`, skips 4 untouched docs, transitions to `STP_READY`, and tests `If-Match: "v1"` stale `409 Conflict`.
3. **`#TF-2026-9910` (Fraud Double-Financing):** `ESCALATED_FRAUD_HOLD` (`610ms`) — Apache Age catches Container `TEMU-441092` already financed under `MT700-8102` + shared IBAN/signatory (`V. K. Menon`).
4. **`#TF-2026-6105` (Cascaded Hygiene + Claused B/L):** Smudged Line 2 OCR (`$72,000` read as `$92,000`, `conf 0.68`) cascades into math & LC cap blockers (`cascaded_from: ["HYG-6105-CONF-01"]`), plus a genuine UCP 600 Art. 27 Claused B/L (`14 outer fiber drums wet on loading`). Fixing the single OCR digit clears both cascaded blockers in `165ms`.
5. **`#TF-2026-5502` (25-Row Line-Item + Active Learning `PROP-105`):** Aligns 25 mixed `MT`/`KG`/`EA` rows in `38ms`, resolves vendor alias `SRV-9042B -> SKU-9042`, and feeds `POST /cross-doc/feedback` to generate `PROP-105` (`<= 1.5%` bulk grain tolerance).
6. **`#TF-2026-4900` (Non-Taxonomy Ad-Hoc Air-Freight):** Executes 3 caller-supplied `inline_rules[]` in `fast_deterministic` mode (`184ms`) with zero Designer rulebook.
7. **Cross-Domain Blueprints:** `#PO-2026-4410` (3-way Invoice + SAP PO + GRN line-item price/alias reconciliation) & `#IRS-2026-4410` (IRS 1040 + W-2 fuzzy name/SSN resolution `Vasit Kumar / Asit Kumar`).

---

## 5. Complete Audit of Context, NotebookLM Sources & Drive Files Used

### 5.1 NotebookLM Knowledge Base (`IDP Project` — 12 Sources)
1. `IDP Strategic Pillars [Draft]` (Google Slides & PDF) — 2027 3 Pillars, 9 Initiatives, December 2027 Win Gates, hard dependency ordering.
2. `2.3 IDP Items - Sheet1` & `2.4 IDP Items` (Google Sheets) — Active engineering backlog, spillover items (`DXP-29589` Standalone AI Processor, Cross-Doc Case Cross-Ref, Markdown Pre-Processing, KLEAR Data Studio, HITL Agent Learning, Redaction Node Separation, Mulesoft), owners & PD estimates, client requests (Wells Fargo, Sedgwick, Insignia Financial `DXP-36610`/`DXP-36772`).
3. `OFFICIAL Iron Mountain Insight DXP Product Roadmap.pdf` — DXP 2.2 (Spring '26), 2.3 (Fall/Q4 '26), 2.4 (Q1 '27), 3.0 (Winter/Q2 '27) capabilities across Unify (SPOG), Manage, Organize, Discover (Zero-Copy ROT), and Governance.
4. `Demo Script: Iron Mountain InSight® IDP`, `Everest 2027 — Slide-by-Slide Conversational Talk Track (Slides 1–37) V7`, & `Everest-2027-Readout-Deck-FINAL.pdf` — End-to-end demo narrative, upload/completeness/splitting/amendment delta flows, and 2.1–2.3 shipped feature framing.
5. `Gartner IDP Magic Quadrant Briefing Deck.pdf` & `Copy of Feb 2026 Forrester DMAP Briefing.pdf` — Analyst evaluation criteria, market positioning, and competitive differentiation.
6. `IDP Product Strategy Plan` & `IDP and HITL Portfolio Handover` (Prior Gemini Chat Histories in NotebookLM) — Full decision log including Reducto call analysis (`R1` / `R1 mini`), CTO Cross-Doc Quality Matrix ask, and V1 -> V2 -> V3 architectural refinements.

### 5.2 Google Drive Artifact Suites Generated & Reconciled
1. **`IDP_2027_Complete_Execution_Suite` (Target Folder `1IUp0Daq40zwHe8vyzafxt_9JeCcs9QEm` — Updated to V2):**
   - `01_Strategy_and_Vision/IDP_2027_Reconciled_Strategy_and_Vision_Deck.pptx` (13-slide strategy deck).
   - `02_Master_Execution_Tracker_and_Jira_Import/IDP_2027_Master_Execution_Tracker_and_Jira_Import_V2.xlsx` (7-tab workbook with all 35 stories / 509 PD).
   - `03_PRDs_for_All_9_Epics_and_29_Stories/PRD_Pillar_01_Distribution_Epics_1.1_to_1.3.docx`, `PRD_Pillar_02_IP_Epics_2.1_to_2.3.docx`, and `PRD_Pillar_03_Trust_and_CTO_CrossDoc_Epics_3.1_to_3.3_V2.docx`.
   - `04_UI_Screens_and_End_to_End_User_Flows/End_to_End_Click_by_Click_User_Flows_V2.md` + `Screen_01`–`Screen_08` PNGs.
   - `05_Developer_API_MCP_and_Trade_Finance_Contracts/openapi_insight_dxp_idp_v2.4_V2.yaml`, `IDP_Developer_API_and_MCP_Integration_Guide_V2.md`, `Trade_Finance_5Bucket_Samples_and_Benchmarks_V2.xlsx`.
   - `06_Cursor_Handoff_and_Context/CURSOR_CONTEXT_HANDOFF.md`.
2. **`EPIC_3_3_Cross_Document_API_and_Context_Engine` (V3 Engineering-Ready Suite):**
   - `PRD_EPIC_3_3_Cross_Document_API_and_Context_Engine_V3.docx`, `EPIC_3_3_Execution_Tracker_and_Domain_Workbooks_V3.xlsx`, `openapi_cross_doc_api_v2.4_V3.yaml`, 3 architecture diagrams (`01`–`03`), 5 UI screens (`UI_01`–`UI_05`), `EPIC_3_3_Designer_and_Runtime_UI_Deck.pptx`, and 130s HD walkthrough video + narrated HTML/voiceover script.
3. **`Trade_Finance_Demo_Kit` (Folder `1x92upy6qT_yl_NN14gVWb5tpFyCR39B6` — 49-File Runnable Kit):**
   - `01_Hero_Document_Packets/` (6 complete packets, 28 realistic PDFs, 6 SWIFT MT700 files, 6 `CaseSnapshot` JSONs with BBoxes).
   - `02_Master_Workbook_and_Seeding/` (`Trade_Finance_Demo_Master_Workbook.xlsx`, `seed_klear_and_age_graph.sql`).
   - `03_Lean_Rulebook_and_API_Payloads/` (`rulebook_trade_finance_ucp600_v1.4.2.json`, `expected_5_bucket_responses.json`, `delta_rerun_and_feedback_events.json`).
   - `04_Scale_and_Benchmark_Suite/` (`tf_scale_batch_500_cases.jsonl`, `scale_benchmark_summary.json`).

---

## 6. Copy-Paste Cursor Continuation Prompt (Start Building Immediately)

```markdown
You are acting as Principal Product Architect & Staff Full-Stack/AI Engineer for Iron Mountain InSight® DXP (IDP & HITL Portfolio).
Read @CURSOR_CONTEXT_HANDOFF.md completely before writing any specs or code.

Non-negotiable guardrails for every artifact you generate:
1. ZERO composite percentage scoring (ZERO_COMPOSITE_PERCENTAGE_NON_COMPENSATORY_GATES): always use the 5 explicit output buckets (errors_and_discrepancies, auto_corrections, recommendations, fraud_and_risk_signals, proactive_insights) and 4 dispositions (STP_READY, ACTION_REQUIRED, ESCALATED_FRAUD_HOLD, PARTIAL_ENGINE_DEGRADED).
2. Sovereign model provenance (US_EU_OPEN_WEIGHTS_ONLY): only IBM Granite, Google Gemma, Meta Llama, Mistral, ModernBERT, and Docling-extended. Never reference Chinese base models.
3. Preserve exact Story IDs (S01–S27, S28-1..S28-7, S29), owners, person-days (509 PD total), and DXP 2.4 (Q1 '27) -> 3.0 (Q2 '27) release alignment.

Next Tasks to Execute:
1. Decompose EPIC-1.1..1.3, EPIC-2.1..2.3, and EPIC-3.1..3.2 stories (S01–S27) into engineering sub-stories with Gherkin acceptance criteria, API contracts, and Jira CSV import rows matching the depth of EPIC-3.3 (S28-1..S28-7).
2. Scaffold the Python FastAPI reference service for POST /v1/idp/cross-doc/analyze, PATCH /v1/idp/cases/{case_id}/events (with ETag If-Match 409 handling & dirty-node DAG recalculation), and POST /v1/idp/cross-doc/feedback backed by PostgreSQL (PG_TRGM + KLEAR tables) and Apache Age Cypher queries.
3. Build the React + TypeScript UI components for DXP Designer Rule Studio and DXP Runtime 5-Bucket Dual-BBox HITL Workspace (reference: Master Execution Tracker V2 xlsx in Project uploads).
```