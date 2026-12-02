---
title: Internal adoption backlog (Pillar 01 · EPIC-1.4–1.8)
generated: 2026-12-02
sources:
  - internal/apac-requirements-2026-12-02.md
  - 2.4 IDP Items sheet
  - Master Execution Tracker V2 (S01–S29 unchanged)
stakeholder_priority: Paras Bansal, Ajay, Rajesh, Anand, Pravin Jesudas, Amudha
---

# Pillar 01 — Internal adoption & large internal programs

**Intent:** Enable regional leads and large internal programs to use **DXP as IDP** without custom one-offs. Stories **S30–S49** sit under **Pillar 01** (not a fourth pillar). **S01–S29** are unchanged. Net-new flagship deployments stay on **`S03`** / **`S05`**; this epic set prioritizes **platform gaps** driven by existing commitments (SCB, Wells Fargo, Insignia, Sedgwick, APAC/LATAM).

| Metric | V2 core (2026-12-01) | V2 + internal adoption |
|--------|----------------------|-------------------------|
| Pillars | 3 | **3** |
| Epics | 9 | **14** (EPIC-1.4–1.8 under Pillar 01) |
| Stories | 35 | **55** |
| PD (sheet sum) | 509 | **696** (+ S31, S47, S48, S49 PD TBD) |

**Epic taxonomy:** Five dashboard rows **EPIC-1.4** … **EPIC-1.8** mirror the former 4.1–4.5 themes (not a single parent epic row).

## Narrative

1. **EPIC-1.4 (multi-tenant & ops)** — Paras/Jiji/Balaji: Conductor visibility for support, environment throughput sizing (FWD/Singapore GCP), uploader staging/throttling transparency → **`S03`**, **`S05`**.
2. **EPIC-1.5 (IPA triggers)** — Paras/SCB/Insignia: custom context states, field-level metadata triggers, HAL wait-task on platform (**2.3.p2**) → **`S21`**.
3. **EPIC-1.6 (RFP automation)** — Paras: 2.3 custom eForms (~2 sprints), HTML→DOCX, optional LLM flow-diagram embed; Appraise inline edit is **contracting**.
4. **EPIC-1.7 (LATAM HITL)** — Pravin / LATAM Project A: table columns, validations, bbox disable, exceptions-only view, admin/labeler → **`S28-7`**.
5. **EPIC-1.8 (customer commitments)** — Wells Fargo (HITL + SLM), SCB OpenDecision/JEv, Insignia **DXP-36610** / **DXP-36772** → **`S27`**; Sedgwick platform IDP → **`S03`** (Rajesh/**Amudha**/FDE).

## Epic summary

| Epic | Name | Stories | PD (in sheet) | Priority stakeholders |
|------|------|---------|---------------|------------------------|
| EPIC-1.4 | APAC Multi-Tenant Capacity & Ops Visibility | S30–S33 | 37 (+ S31 TBD) | Paras, Rajesh, Ajay |
| EPIC-1.5 | IPA Workflow Triggers & HAL Platformization | S34–S37 | 38 | Paras |
| EPIC-1.6 | RFP Document Automation | S38–S41 | 40 | Paras |
| EPIC-1.7 | LATAM HITL Platform Extensibility | S42–S47 | 62 (+ S47 TBD) | Pravin |
| EPIC-1.8 | 2.4 Customer Commitments | S48–S49 | TBD | Paras, Rajesh, Amudha, Anand |

## Story table (S30–S49)

| Story | Epic | Title | Est. PD | Release | Owner | Priority stakeholder | Jira / overlap |
|-------|------|-------|---------|---------|-------|----------------------|----------------|
| S30 | 1.4 | Support-scoped Conductor UI (iframe + audit) | 12 | 2.4 | Balaji / IPA | Paras | → S03, S05 |
| S31 | 1.4 | Multi-tenant onboarding capacity calculator | **TBD** | 2.4–3.0 | Jiji / Sak | Paras | → S03, S05 |
| S32 | 1.4 | Uploader staging & throttling observability | 15 | 2.3–2.4 | Balaji | Jiji | → S04 |
| S33 | 1.4 | Tenant placement / throughput dashboard | 10 | 2.4 | Anand / DevOps | Rajesh | → S03 |
| S34 | 1.5 | Custom context-state workflow triggers | 12 | 2.4 | Shyam / IPA | Paras | |
| S35 | 1.5 | Field-scoped metadata triggers (CRN, etc.) | 12 | 2.4 | Shyam / IPA | Paras | Insignia pattern |
| S36 | 1.5 | Doc-type–scoped asset-updated triggers | 8 | 2.4 | IPA Team | Paras | |
| S37 | 1.5 | HAL platform wait-task (replace classic ingest) | 6 | 2.3.p2 | Paras / Pra | Paras | **→ S21** |
| S38 | 1.6 | RFP custom eForm screens in 2.3 UI | 20 | 2.4 | Pavan | Paras | ~2 sprints |
| S39 | 1.6 | HTML → DOCX template population | 10 | 2.4 | Balaji | Paras | |
| S40 | 1.6 | LLM flow-diagram embed in DOCX | 8 | 2.4 | Agentic | Paras | |
| S41 | 1.6 | Appraise inline DOCX (licensing path) | 2 | 2.4 | Balaji | Paras | |
| S42 | 1.7 | HITL hide/customize table columns | 10 | 2.4 | Suresh / Varun | Pravin | → S28-7 |
| S43 | 1.7 | HITL dropdowns & validations | 10 | 2.4 | Suresh / Varun | Pravin | |
| S44 | 1.7 | HITL bbox disable | 8 | 2.4 | Suresh | Pravin | |
| S45 | 1.7 | HITL exceptions-only view | 12 | 2.4 | Suresh / Varun | Pravin | |
| S46 | 1.7 | HITL admin vs labeler / task priority | 12 | 2.4 | Suresh | Pravin | |
| S47 | 1.7 | Configurable table extract/split in workflow | **TBD** | 2.4–3.0 | Balaji / Shyam | Pravin | |
| S48 | 1.8 | Wells Fargo HITL + SLM + volume perf | **TBD** | 2.4–3.0 | Rajesh / Akshat | Rajesh, Anand | WF tab |
| S49 | 1.8 | SCB OpenDecision/JEv; Insignia redaction; Sedgwick | **TBD** | 2.4–3.0 | Paras / FDE | Paras, Rajesh, Amudha | DXP-36610,36772; → S03, **S27** |

## Workbook

- `/cursor/stores/self/uploads/suite_v2_02_Master_Execution_Tracker_and_Jira_Import_IDP_2027_Master_Execution_Tracker_and_Jira_Import_V2.xlsx`
- Supplemental ingest mirror under `internal/drive-ingest-supplemental/.../idp_2027_master_execution_tracker_and_jira_import_v2.xlsx`

Migration script: `internal/migrate_pillar01_internal_adoption.py` (EPIC-1.4–1.8; 3-pillar rollup).