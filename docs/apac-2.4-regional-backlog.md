---
title: APAC & 2.4 Regional Backlog (Pillar 04)
generated: 2026-12-02
sources:
  - internal/apac-requirements-2026-12-02.md (Drive 136L4NbN-5czfBKQmDtzmLkcS8_IuGwQxFG0huA7Tq14)
  - 2.4 IDP Items sheet (Drive 1tGP-bYeiFoBRn4g1FhBL7n7RkPUM17Wz1R3u7syATaY)
  - Master Execution Tracker V2 (S01–S29 unchanged)
stakeholder_priority: Pravin Jesudas, Paras Bansal, Rajesh, Anand
---

# Pillar 04 — Regional Delivery & DXP Platform Enablement

**Intent:** Merge **Dec 2 APAC requirements** and **2.4 IDP Items** customer tabs into the IDP 2027 backlog **without removing** core stories **S01–S29**. New stories **S30–S49** (20 rows) roll into the Master Execution Tracker and Jira bulk-import tabs.

| Metric | Before (V2) | After Pillar 04 |
|--------|-------------|-----------------|
| Pillars | 3 | **4** |
| Epics | 9 | **14** |
| Stories | 35 (S01–S29) | **55** (S01–S49) |
| PD (sheet sum) | 509 | **696** + **4 stories PD TBD** (S31, S47, S48, S49) |

**Implementation leads (from 2.4 sheet roster):** Platform — Shyam Sunder (IPA), Akshat (Models), Kadir/DevOps; Implementation — **Paras** (HITL), **Pravin** (IPA), **Rajesh** (Models), **Anand**/Vidya (DevOps).

## Narrative

1. **APAC ops (EPIC-4.1)** — Paras/Jiji/Balaji: Conductor visibility for support, environment throughput sizing before onboarding (FWD/Singapore GCP), and uploader staging/throttling transparency. Maps to deployment/VPC stories **S03**, **S05**.
2. **IPA triggers (EPIC-4.2)** — Paras/SCB/Insignia: custom context states, field-level metadata triggers, HAL wait-task on platform (**2.3.p2**). HAL pattern links **S21** (consent/HITL learning).
3. **RFP automation (EPIC-4.3)** — Paras: 2.3 custom eForms (~2 sprints), HTML→DOCX, optional LLM flow-diagram embed; Appraise inline edit is **contracting**, not a multi-week build.
4. **LATAM HITL (EPIC-4.4)** — Pravin / LATAM Project A: table columns, validations, bbox disable, exceptions-only view, admin/labeler — extends **S28-7** runtime/designer HITL direction.
5. **Customer commitments (EPIC-4.5)** — Wells Fargo (HITL + SLM), SCB OpenDecision/JEv, Insignia **DXP-36610** / **DXP-36772** (redaction → **S27**), Sedgwick platform IDP (→ **S03**).

## Epic summary

| Epic | Name | Stories | PD (in sheet) | Priority stakeholders |
|------|------|---------|---------------|------------------------|
| EPIC-4.1 | APAC Multi-Tenant Capacity & Ops Visibility | S30–S33 | 37 (+ S31 TBD) | Paras, Rajesh, Jiji |
| EPIC-4.2 | IPA Workflow Triggers & HAL Platformization | S34–S37 | 38 | Paras |
| EPIC-4.3 | RFP Document Automation | S38–S41 | 40 | Paras |
| EPIC-4.4 | LATAM HITL Platform Extensibility | S42–S47 | 62 (+ S47 TBD) | Pravin |
| EPIC-4.5 | 2.4 Customer Commitments | S48–S49 | TBD | Paras, Rajesh, Anand |

## Story table (S30–S49)

| Story | Epic | Title | Est. PD | Release | Owner | Priority stakeholder | Jira / overlap |
|-------|------|-------|---------|---------|-------|----------------------|----------------|
| S30 | 4.1 | Support-scoped Conductor UI (iframe + audit) | 12 | 2.4 | Balaji / IPA | Paras | → S03, S05 |
| S31 | 4.1 | Multi-tenant onboarding capacity calculator | **TBD** | 2.4–3.0 | Jiji / Sak | Paras | → S03, S05 |
| S32 | 4.1 | Uploader staging & throttling observability | 15 | 2.3–2.4 | Balaji | Jiji | → S04 |
| S33 | 4.1 | Tenant placement / throughput dashboard | 10 | 2.4 | Anand / DevOps | Rajesh | → S03 |
| S34 | 4.2 | Custom context-state workflow triggers | 12 | 2.4 | Shyam / IPA | Paras | |
| S35 | 4.2 | Field-scoped metadata triggers (CRN, etc.) | 12 | 2.4 | Shyam / IPA | Paras | Insignia pattern |
| S36 | 4.2 | Doc-type–scoped asset-updated triggers | 8 | 2.4 | IPA Team | Paras | |
| S37 | 4.2 | HAL platform wait-task (replace classic ingest) | 6 | 2.3.p2 | Paras / Pra | Paras | **→ S21** |
| S38 | 4.3 | RFP custom eForm screens in 2.3 UI | 20 | 2.4 | Pavan | Paras | ~2 sprints |
| S39 | 4.3 | HTML → DOCX template population | 10 | 2.4 | Balaji | Paras | |
| S40 | 4.3 | LLM flow-diagram embed in DOCX | 8 | 2.4 | Agentic | Paras | Python skill module |
| S41 | 4.3 | Appraise inline DOCX (licensing path) | 2 | 2.4 | Balaji | Paras | Contracting, not 4wk dev |
| S42 | 4.4 | HITL hide/customize table columns | 10 | 2.4 | Suresh / Varun | Pravin | → S28-7 |
| S43 | 4.4 | HITL dropdowns & validations | 10 | 2.4 | Suresh / Varun | Pravin | |
| S44 | 4.4 | HITL bbox disable | 8 | 2.4 | Suresh | Pravin | |
| S45 | 4.4 | HITL exceptions-only view | 12 | 2.4 | Suresh / Varun | Pravin | |
| S46 | 4.4 | HITL admin vs labeler / task priority | 12 | 2.4 | Suresh | Pravin | |
| S47 | 4.4 | Configurable table extract/split in workflow | **TBD** | 2.4–3.0 | Balaji / Shyam | Pravin | |
| S48 | 4.5 | Wells Fargo HITL + SLM + volume perf | **TBD** | 2.4–3.0 | Rajesh / Akshat | Rajesh, Anand | WF tab |
| S49 | 4.5 | SCB OpenDecision/JEv; Insignia redaction; Sedgwick | **TBD** | 2.4–3.0 | Paras / FDE | Paras, Rajesh | DXP-36610,36772; → S03, **S27** |

## Source traceability

| Source item | Backlog home |
|-------------|--------------|
| Conductor UI / 1000 IPA cap | S30 |
| FWD / capacity calculator / Sak benchmarks | S31, S32, S33 |
| Custom context + CRN metadata triggers | S34–S36 |
| HAL wait task 2.3.p2 | S37 (+ S21) |
| RFP eForms, DOCX, diagram, Appraise | S38–S41 |
| LATAM-Project A (6 rows) | S42–S47 |
| WellsFargo tab | S48 |
| SCB OpenDecision/JEv | S49 |
| Insignia DXP-36610/36772 | S49 (+ S27) |
| Sedgwick FINIX / platform IDP | S49 (+ S03) |

## Workbook

Updated copies:

- `/cursor/stores/self/uploads/suite_v2_02_Master_Execution_Tracker_and_Jira_Import_IDP_2027_Master_Execution_Tracker_and_Jira_Import_V2.xlsx`
- `/cursor/stores/bc-3abc469c-8d2d-4b94-959e-39f0eced03e4/internal/drive-ingest-supplemental/.../idp_2027_master_execution_tracker_and_jira_import_v2.xlsx`

Tabs touched: `Master_Story_Tracker`, `Jira_Bulk_Import_Ready`, `Execution_Dashboard` (new **Priority Stakeholder** column on master tracker).