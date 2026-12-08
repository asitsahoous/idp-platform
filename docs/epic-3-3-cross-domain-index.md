# EPIC-3.3 Cross-Document Analysis API & Context Engine — Index

This page indexes all cross-domain / cross-document specifications, code modules, rule catalogs, and external Google Drive engineering artifacts for **EPIC-3.3** (`S28-1` through `S28-7`, plus `S29`).

> **Scope note:** EPIC-3.3 sits in **Pillar 03: Trust** (and supports **Pillar 02: IP** via Trade Finance UCP 600). It defines **one shared cross-document engine** on PostgreSQL 16 (`JSONB`, `pg_trgm`, `pgvector`, Apache Age) serving two use cases:
> 1. **Use Case 1 (Core IDP):** Boost classification, document splitting, and extraction accuracy via within-case post-validation, across-case element pattern learning, and compounding domain knowledge.
> 2. **Use Case 2 (Content Management):** Detect fraud patterns and run multi-hop graph reasoning across documents and cases on the same underlying engine.

---

## 1. Repository Documentation (GitHub `main`)

| Topic | Path | Notes |
|---|---|---|
| Complete 2027 context handoff (EPIC-3.3 stories `S28-1`..`S28-7`, 12-rule UCP 600 pack, 6 hero cases) | [`CURSOR_CONTEXT_HANDOFF.md`](../CURSOR_CONTEXT_HANDOFF.md) | Canonical repo context transfer |
| Cursor rules mirror of 2027 context | [`.cursor/rules/idp-2027-context.md`](../.cursor/rules/idp-2027-context.md) | Same architectural guardrails |
| Rule catalog & cross-document discrepancy engine | [`rule-catalog-and-discrepancy-engine.md`](rule-catalog-and-discrepancy-engine.md) | Mental model, catalog schema, executable rules |
| Milestone M3: multi-document packets & cross-doc verification | [`m3-packet-classification-segmentation.md`](m3-packet-classification-segmentation.md) | Packet lifecycle, 1-based page invariant, stage rollup |
| Trade Finance IDP package (`trade_finance_idp` v1) | [`trade-finance-idp-package.md`](trade-finance-idp-package.md) | 69 doc types, 6 modeled types, 7 executable UCP/ISBP checks |
| Trade Finance sample stack & report | [`trade-finance-sample-stack.md`](trade-finance-sample-stack.md), [`trade-finance-sample-report.md`](trade-finance-sample-report.md) | Sample packet fixtures and output report |
| Trade Finance corpus manifest example | [`trade-finance-corpus-manifest.example.json`](trade-finance-corpus-manifest.example.json) | Example corpus manifest JSON |
| Standing contracts (domain packs, packet proof, forensic signals) | [`standing-contracts.md`](standing-contracts.md) | Domain pack layout and forensic signal boundaries |
| Internal adoption backlog (`EPIC-1.7` LATAM HITL overlap with `S28-7`) | [`internal-adoption-backlog.md`](internal-adoption-backlog.md) | Story cross-references |
| Continual learning loop overview | [`learning-loop.md`](learning-loop.md) | Across-case learning and harness gates |
| Google Drive general index | [`drive-index.md`](drive-index.md) | Top-level Drive folders (Nov 2026 snapshot) |

---

## 2. Repository Implementation (Cross-Document Engine & Rule Catalogs)

| Component | Path | Purpose |
|---|---|---|
| Declarative discrepancy engine | [`src/idp_platform/rules/engine.py`](../src/idp_platform/rules/engine.py) | Deterministic cross-document rule evaluation |
| Rule catalog registry | [`src/idp_platform/rules/registry.py`](../src/idp_platform/rules/registry.py) | Catalog loading, validation, and digest pinning |
| Packet comparison entrypoints | [`src/idp_platform/packets/comparisons.py`](../src/idp_platform/packets/comparisons.py) | Sector entrypoints for `POST /v1/packets/{id}/comparisons` |
| Trade Finance rule catalog (`ucp_isbp_lc_v1`) | [`catalog.json`](../src/idp_platform/domains/rule_catalogs/trade_finance/ucp_isbp_lc_v1/catalog.json) · [`README.md`](../src/idp_platform/domains/rule_catalogs/trade_finance/ucp_isbp_lc_v1/README.md) | UCP 600 / ISBP 821 cross-document rules |
| Healthcare rule catalog (`claim_scrub_v1`) | [`catalog.json`](../src/idp_platform/domains/rule_catalogs/healthcare/claim_scrub_v1/catalog.json) · [`README.md`](../src/idp_platform/domains/rule_catalogs/healthcare/claim_scrub_v1/README.md) | Illustrative second sector catalog (cross-domain proof) |

---

## 3. Google Drive Engineering Suite (`EPIC_3_3_Cross_Document_API_and_Context_Engine`)

> **Access note:** Keep this repository private. Links below point to the team's Google Drive suite; Drive permissions control access.

- **Root EPIC-3.3 Drive folder:** [EPIC_3_3_Cross_Document_API_and_Context_Engine](https://drive.google.com/drive/folders/1v-Gy1fHVNTNvzcgij9Q7F4YIOqKIoHIJ)
- **Canonical Master Execution Tracker (V3.1 Control Plane):** [IDP 2027 Master Execution Tracker](https://docs.google.com/spreadsheets/d/1k2i-yHPvRkBmrH4mjNRj2femgbAhxe2j7FKK1vOKjyg/edit)

### 3.1 PRD, OpenAPI Contract, and Workbooks

| Artifact | Type | Link |
|---|---|---|
| Package README | MD | [open](https://drive.google.com/file/d/1WgLgVrSQSOVzcnHBjqm3-bXpDhDsjxcZ/view) |
| Engineering-Ready PRD (`PRD_EPIC_3_3_Cross_Document_API_and_Context_Engine.docx`) | DOCX | [open](https://drive.google.com/file/d/19fz-W-zPxNMNSoPWgy0Mdu8KE8JU3aCz/view) |
| OpenAPI 3.1 Contract (`openapi_cross_doc_api_v2.4.yaml`) | YAML | [open](https://drive.google.com/file/d/1nqCbiRmWg83u7kLa2MVa7srPA3N7WTy3/view) |
| 5-Bucket Sample Payloads (`Cross_Doc_5_Bucket_Sample_Payloads.json`) | JSON | [open](https://drive.google.com/file/d/1ixGH4u7XTB7vi_xK4NMPsfbDK_yQ9Grd/view) |
| Execution Tracker & Domain Workbooks (`EPIC_3_3_Execution_Tracker_and_Domain_Workbooks.xlsx`) | XLSX | [open](https://drive.google.com/file/d/1FU1agvrLSmx1hkP_79MsRdwSIYCL5l0D/view) |

### 3.2 Architecture Diagrams

| Artifact | Type | Link |
|---|---|---|
| `01_System_and_API_Architecture.png` | PNG | [open](https://drive.google.com/file/d/1FIy6g90OG-Nk8y3-tLLGWZPj_ktbePLn/view) |
| `02_Data_and_Storage_Architecture.png` | PNG | [open](https://drive.google.com/file/d/1ORuuoe4NuHFQiIgiSXECIxZ1-obNo3jX/view) |
| `03_HITL_Delta_Rerun_and_Self_Learning_Sequence.png` | PNG | [open](https://drive.google.com/file/d/1r-t3iPKmZfEX394BLU2nOLjn9VCfey_5/view) |

### 3.3 UI Screens, Deck, and Walkthrough

**EPIC-3.3 engineer onboarding** · [Narrated engineering walkthrough (11:53)](https://drive.google.com/file/d/1eyBzocd17zDJ_KqwdUOnqNavyKybFvH-/view?usp=drivesdk) · [Engineer handoff ZIP](https://drive.google.com/file/d/1TcEMYG_aL_1_eYJHNBN_URZm3ynaWUIQ/view?usp=drivesdk)

The walkthrough covers the shared engine architecture, the Trade Finance case and the build sequence. The ZIP includes the video, setup guide, captions, transcript and a runnable packet smoke test. Both files are in the IDP 2027 Strategy Drive folder.

| Artifact | Type | Link |
|---|---|---|
| Designer & Runtime UI Deck (`EPIC_3_3_Designer_and_Runtime_UI_Deck.pptx`) | PPTX | [open](https://drive.google.com/file/d/1kSCmc2V_arFx9z7KxLt3ZWhlJO2OOl7v/view) |
| `UI_01_Designer_Independent_Engines_and_Rule_Studio.png` | PNG | [open](https://drive.google.com/file/d/176AQ4_h57P7Q7bFsJsDy_UoG68JYNtXh/view) |
| `UI_02_Designer_Active_Learning_and_Version_Rollback.png` | PNG | [open](https://drive.google.com/file/d/1k8hvR_qPsGkTOttOA3uBKZXVB8HrTfk9/view) |
| `UI_03_Runtime_API_Results_Inspector_5_Buckets.png` | PNG | [open](https://drive.google.com/file/d/1FEGOarjUwuSuyyvEByGkppwMuxRl7sy7/view) |
| `UI_04_Runtime_Dual_BBox_HITL_and_Live_Delta_Rerun.png` | PNG | [open](https://drive.google.com/file/d/1hWbCwubxh2xrgx-3KKbH5fVjCvx8uHVQ/view) |
| `UI_05_Runtime_Apache_Age_Entity_and_Fraud_Graph.png` | PNG | [open](https://drive.google.com/file/d/1HqvO0dxF_9s1vYu9Ri5fEZayNuTKLcGP/view) |
| Walkthrough Folder (`04_Walkthrough_Video`) | Folder | [open](https://drive.google.com/drive/folders/1rN657UKpFRAnBX1XM8Fo3eWa7-eDjkoS) |
| Narrated Interactive Walkthrough (`EPIC_3_3_Narrated_Interactive_Walkthrough.html`) | HTML | [open](https://drive.google.com/file/d/1g7_0fYH6Y9Ic9z-TltTiWy8jww40444Y/view) |
| Walkthrough Voiceover Script (`EPIC_3_3_Walkthrough_Voiceover_Script.md`) | MD | [open](https://drive.google.com/file/d/1AVIdiCmx6KPKb3M7-8xjrs6sUjR7oQ54/view) |
| Walkthrough Video (`EPIC_3_3_Cross_Document_API_and_Context_Engine_Walkthrough.mp4`) | MP4 | [open](https://drive.google.com/file/d/1xy4Hc8Yq0BkH13u_8sJBJVKRj3ObbMCy/view) |

### 3.4 Trade Finance Runnable Demo Kit

- **Demo Kit Drive folder:** [Trade_Finance_Demo_Kit](https://drive.google.com/drive/folders/1IszXkUQ-7lTvuFccrckMV9hushs6IzXz)

| Artifact | Type | Link |
|---|---|---|
| Demo Kit README | MD | [open](https://drive.google.com/file/d/1goP5pFDTVbARx_GZn-_bFvoA-NDBEe2I/view) |
| Lean 12-Rule UCP 600 Rulebook (`rulebook_trade_finance_ucp600_v1.4.2.json`) | JSON | [open](https://drive.google.com/file/d/1ul6-gyjfa2L39fC2WyDa6o2F5dyhk5jP/view) |
| Expected 5-Bucket Responses (`expected_5_bucket_responses.json`) | JSON | [open](https://drive.google.com/file/d/1duHfx7fnns55bIx8DqCT9-rzQMNlf-Hd/view) |
| Delta Rerun & Feedback Events (`delta_rerun_and_feedback_events.json`) | JSON | [open](https://drive.google.com/file/d/1-tG6Oft-Pjkqyoffpg4dkRLhY04sxgST/view) |
| Non-Taxonomy Inline Requests (`non_taxonomy_inline_requests.json`) | JSON | [open](https://drive.google.com/file/d/1eQWQLR474H47SKdurthHR_3aOvPErw24/view) |
| PostgreSQL KLEAR & Apache Age Seed Script (`seed_klear_and_age_graph.sql`) | SQL | [open](https://drive.google.com/file/d/1cj7VmObNVOPtnP7zaGQXMBC7iCQya84P/view) |
| Master Demo Workbook (`Trade_Finance_Demo_Master_Workbook.xlsx`) | XLSX | [open](https://drive.google.com/file/d/1gZ0l1Pks_Y0hqBQ9ZHZyR-u3zcOLfgg-/view) |
| 500-Case Scale Batch (`tf_scale_batch_500_cases.jsonl`) | JSONL | [open](https://drive.google.com/file/d/1jpVHzi7SsJHA9Dj4S8Dkc-QcNmAzTuSC/view) |
| Scale Benchmark Summary (`scale_benchmark_summary.json`) | JSON | [open](https://drive.google.com/file/d/1lJsmyiR9dHCP2XOmEC-8nbPYJYKOdsZI/view) |

---

## 4. Non-Negotiable Guardrails

1. **Zero Composite Percentage Scoring:** Always return the 5 explicit output buckets (`errors_and_discrepancies`, `auto_corrections`, `recommendations`, `fraud_and_risk_signals`, `proactive_insights`) and 4 non-compensatory dispositions (`ESCALATED_FRAUD_HOLD` > `ACTION_REQUIRED` > `PARTIAL_ENGINE_DEGRADED` > `STP_READY`).
2. **PostgreSQL 16+ Only (Zero New Databases):** Use `JSONB`, `pg_trgm`, `pgvector`, and per-tenant **Apache Age** graphs (`idp_kg_tenant_<uuid>`). Do not introduce Neo4j or separate graph clusters.
3. **US/EU Open Weights Only (`US_EU_OPEN_WEIGHTS_ONLY`):** Permitted families are IBM Granite, Google Gemma, Meta Llama, Mistral, ModernBERT, and `Docling-extended`. Prohibited: Chinese-origin base models/weights (`PaddleOCR`, `Qwen`, `DeepSeek`, `InternVL`).
4. **Phased Delivery:** `M1A` (DXP 2.4 Jan 2027: `S28-2` + header sync) → `M1B` (DXP 2.4 Feb 2027: `S28-1`, `S28-3`, `S28-6`, `S28-5` Phase 1, core UI) → `M2` (DXP 3.0 Q2 2027: `S28-4`, `S28-5` Phase 2, Active Learning Studio).
