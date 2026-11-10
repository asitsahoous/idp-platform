export type PersonaId =
  | 'reviewer'
  | 'engineer'
  | 'buyer'
  | 'partner'
  | 'developer';

export type SurfaceId =
  | 's1-playground'
  | 's2-review'
  | 's3-router-rules'
  | 's4-eval-flywheel'
  | 's5-trust-custody'
  | 's6-commercials-partner'
  | 'epics-catalog';

export interface PersonaSpec {
  id: PersonaId;
  name: string;
  roleTitle: string;
  epicsCovered: string;
  recommendedSurface: SurfaceId;
  secondarySurfaces: SurfaceId[];
  summary: string;
  activeUserBadge: string;
}

export interface SurfaceSpec {
  id: SurfaceId;
  num: string;
  shortTitle: string;
  fullTitle: string;
  flowTemplates: string[];
  epicIds: number[];
  description: string;
}

export interface StoryScreenStep {
  file: string;
  title: string;
  narrative: string;
  kpis: { label: string; value: string; tone?: 'teal' | 'amber' | 'red' | 'green' | 'navy' }[];
  interactiveActionLabel: string;
  interactiveOutcome: string;
  codeOrRecordPreview?: string;
}

export interface StoryAcceptanceRow {
  criterion: string;
  screenFile: string;
  visibleProof: string;
  status: 'covered';
}

export interface StorySpec {
  id: string;
  epicId: number;
  title: string;
  personaAsA: string;
  iWant: string;
  soThat: string;
  flowTemplate: 'T1 Configuration' | 'T2 Queue and review' | 'T2 Queue and review support' | 'T3 Measurement' | 'T4 API and integration' | 'T5 Governance';
  surfaceId: SurfaceId;
  driveFolderId: string;
  screens: StoryScreenStep[];
  acceptanceCriteria: StoryAcceptanceRow[];
}

export interface EpicSpec {
  id: number;
  code: string;
  title: string;
  pillar: string;
  primarySurface: SurfaceId;
  driveFolderId: string;
  summary: string;
  engineeringNote: string;
  storyCount: number;
}

export const PERSONAS: PersonaSpec[] = [
  {
    id: 'reviewer',
    name: 'Exception Reviewer / Adjudicator',
    roleTitle: 'Senior Operations Reviewer (R-1042) & Queue Adjudicator (R-1099)',
    epicsCovered: 'Epics 1, 8.3, 10.4, 11.2',
    recommendedSurface: 's2-review',
    secondarySurfaces: ['s1-playground', 's5-trust-custody'],
    summary:
      'Works in the Review Queue & Side-by-Side Workspace: 1-click Accept/Edit/Reject with mandatory 5-category exception reason codes, 2-reviewer conflict adjudication, signature/stamp presence checks, cross-document discrepancy resolution, and suspected tampering screening.',
    activeUserBadge: 'R-1042 · Maya Lin (Trade Finance & Invoices Queue)',
  },
  {
    id: 'engineer',
    name: 'Platform / Workflow Engineer',
    roleTitle: 'Staff ML & IDP Harness Engineer',
    epicsCovered: 'Epics 2, 3, 5, 11, 12',
    recommendedSurface: 's3-router-rules',
    secondarySurfaces: ['s4-eval-flywheel', 's5-trust-custody'],
    summary:
      'Configures the Calibrated Router (81% cheap path / 19% verification path), authors Plain-Language Rules compiled to versioned schemas with consequence classes, runs the 4-Score Eval Harness, manages the Model Pin Registry, and promotes weekly Label Flywheel recalibrations.',
    activeUserBadge: 'ML-208 · Devon K. (Router v14 · Harness Gate Admin)',
  },
  {
    id: 'buyer',
    name: 'Enterprise Buyer / Operations Lead',
    roleTitle: 'VP Global Document Operations & Compliance Officer',
    epicsCovered: 'Epics 1.4, 1.5, 3.4, 3.5, 4, 8.1, 8.2, 9, 10.3',
    recommendedSurface: 's6-commercials-partner',
    secondarySurfaces: ['s4-eval-flywheel', 's5-trust-custody'],
    summary:
      'Monitors the 5 Core Metrics Dashboard ($0.41 cost/accepted page across 48,210 baseline pages), Outcome Pricing & Clause 9.3 SLA Credits, Tenant-Isolated Gold Set Vault, Verified Redaction Recall Suite, and Attached Reviewer Labor Capacity.',
    activeUserBadge: 'BUYER-01 · Elena Rostova (Global Trade & AP Ops)',
  },
  {
    id: 'partner',
    name: 'SI Partner Engineer / Practice Lead (TCS Lighthouse)',
    roleTitle: 'TCS CoE Delivery Lead & Certified IDP Engineer',
    epicsCovered: 'Epic 7 (7.1–7.5) + Folder 07 Partner Portal',
    recommendedSurface: 's6-commercials-partner',
    secondarySurfaces: ['s3-router-rules', 's1-playground'],
    summary:
      'Operates the TCS Lighthouse Partner Portal & Sandbox: tracks the 3 named lighthouse opportunities, signs outcome-share term sheets (15% Yr 1 / 10% Yr 2), manages the 10-seat certification cohort & practical sandbox exam, and deploys the 6 Reusable Deployment Units with 0 bespoke code commits.',
    activeUserBadge: 'SI-TCS-04 · Rajesh Iyer (TCS IDP Lighthouse CoE)',
  },
  {
    id: 'developer',
    name: 'External / Partner Developer',
    roleTitle: 'Integration Architect & Self-Serve Evaluator',
    epicsCovered: 'Epic 6 (6.1–6.8) + Folder 09 Self-Serve Playground',
    recommendedSurface: 's1-playground',
    secondarySurfaces: ['s3-router-rules', 's5-trust-custody'],
    summary:
      'Tests sample or uploaded documents across Classify, Parse, Split, Extract, and Extract + Deep with live credit metering (1,000 free credits), inspects bounding-box provenance and JSON execution manifests (governed_complete: false), and copies REST / Python / 6-tool MCP snippets.',
    activeUserBadge: 'asit-eval (Free Tier · 1,000 Grant · sk-live-9f2c…)',
  },
];

export const SURFACES: SurfaceSpec[] = [
  {
    id: 's1-playground',
    num: 'S1',
    shortTitle: 'Self-Serve Playground & Dev Console',
    fullTitle: 'Surface 1 · Self-Serve IDP Playground & Developer Console (Epic 6 + Folder 09)',
    flowTemplates: ['T4 API and integration', 'T5 Governance'],
    epicIds: [6],
    description:
      'Interactive 4-sample & custom upload playground across Classify, Parse, Split, Extract, and Extract + Deep with live credit metering, bounding-box overlays, 6-tool MCP server inspector, API key console, and self-serve trust guardrails.',
  },
  {
    id: 's2-review',
    num: 'S2',
    shortTitle: 'Review Queue & 5-Archetype Workspace',
    fullTitle: 'Surface 2 · Exception Review Queue & Side-by-Side Workspace (Epics 1, 8.3, 10.4, 11.2)',
    flowTemplates: ['T2 Queue and review', 'T3 Measurement'],
    epicIds: [1, 8, 10, 11],
    description:
      'Queue SLA monitor (312 open, 964 resolved today, 38s median / 94s p95) and interactive side-by-side workspace covering all 5 exception archetypes: Standard Field Correction, 2-Reviewer Adjudication, Presence Check, Cross-Doc Discrepancy, and Suspected Tampering.',
  },
  {
    id: 's3-router-rules',
    num: 'S3',
    shortTitle: 'Router, Plain-Language Rules & Pins',
    fullTitle: 'Surface 3 · Multi-Model Router, Plain-Language Rules & Verification Gates (Epics 2, 5.4, 5.5, 12)',
    flowTemplates: ['T1 Configuration', 'T2 Queue and review support', 'T5 Governance'],
    epicIds: [2, 5, 12],
    description:
      'Calibrated Router (81% cheap / 19% reasoning path), interactive Model Slot Swapper with Calibration Invalidation Alert, 3-Pipeline Comparison Matrix, Plain-Language Rule Compiler with consequence budgets, Model Pin Registry, and 9-Condition Vendor Scorecard.',
  },
  {
    id: 's4-eval-flywheel',
    num: 'S4',
    shortTitle: 'Eval Harness, Calibration & Flywheel',
    fullTitle: 'Surface 4 · Eval Harness, Calibration & Label Flywheel Hub (Epics 1.5, 3, 11)',
    flowTemplates: ['T3 Measurement', 'T5 Governance'],
    epicIds: [1, 3, 11],
    description:
      'Five Core Metrics & 48,210-page Baseline Dashboard, Four Separate Harness Scores (zero composite score), Omission vs. Fabrication table, Interactive Calibration Curve (ECE <= 0.05), Tenant Gold Set Vault, and Label Flywheel Compounding Loop.',
  },
  {
    id: 's5-trust-custody',
    num: 'S5',
    shortTitle: 'Trust, Provenance, Redaction & Forensics',
    fullTitle: 'Surface 5 · Trust, Provenance, Redaction & Forensics Custody (Epics 3.4, 3.5, 5.1–5.3, 9, 10)',
    flowTemplates: ['T5 Governance', 'T3 Measurement'],
    epicIds: [3, 5, 9, 10],
    description:
      'SHA-256 Ingestion Fingerprint, 4-Record Append-Only Provenance Explorer, 100/100 Tamper Test & 1-Year Replay/Re-Execution Simulator, Redaction Scope Manifest (RED-SCOPE-04) & Recall/Layer Suite, and Forensics Blind Bake-Off (WAITS gate).',
  },
  {
    id: 's6-commercials-partner',
    num: 'S6',
    shortTitle: 'Outcome Commercials & SI Partner Portal',
    fullTitle: 'Surface 6 · Outcome Commercials, Attached Labor & SI Partner Portal (Epics 4, 7, 8 + Folder 07)',
    flowTemplates: ['T1 Configuration', 'T3 Measurement', 'T4 API and integration'],
    epicIds: [4, 7, 8],
    description:
      'Accepted-Page Metering & Rate Card (Claims BLOCKED without baseline), Guaranteed Exception Ceilings & Clause 9.3 SLA Credit Calculator, Attached Labor 80% Capacity Gate, Single-Line Customer Invoice, and TCS SI Partner Lighthouse Portal & 6 Deployment Units.',
  },
  {
    id: 'epics-catalog',
    num: 'E1–12',
    shortTitle: 'All 12 PRD Epics & 66 Story Journeys',
    fullTitle: 'PRD Story Screens Catalog · All 12 Epics & 66 Click-Through Story Sequences (Folder 08 + Folder 09)',
    flowTemplates: ['T1 Configuration', 'T2 Queue and review', 'T3 Measurement', 'T4 API and integration', 'T5 Governance'],
    epicIds: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    description:
      'Complete epic-by-story interactive explorer mapping every folder in "08 · PRD Story Screens" and "09 · Self-Serve Playground" with multi-screen steppers, sequence.md narratives, interactive state proof actions, and acceptance_map.csv tables.',
  },
];

export const EPICS: EpicSpec[] = [
  {
    id: 1,
    code: 'Epic 01',
    title: 'Native Exception Review Queue with SLAs',
    pillar: 'Pillar 1 · The Closed Loop (Flagship)',
    primarySurface: 's2-review',
    driveFolderId: '1sGdqS8zoSufj23yvaYLhjgwCt9sE97qk',
    summary:
      'At $36/hr and 2–5 minutes per exception, each exception costs $1.20–$3.00. The review queue makes exception cost visible and controllable with side-by-side source regions, mandatory 5-category reason codes, conflict adjudication, SLA alarms, and 5 core metrics.',
    engineeringNote:
      'Consumes router output at field level. Evidence regions come from OCR and Docling layout output. Review actions write to an append-only event log feeding provenance (Epic 5), labels (Epic 11), and metering (Epic 4).',
    storyCount: 8,
  },
  {
    id: 2,
    code: 'Epic 02',
    title: 'Calibrated Router + Selective Verification',
    pillar: 'Pillar 1 · The Closed Loop',
    primarySurface: 's3-router-rules',
    driveFolderId: '1SpPt9O9vl8yV4NPyz7TPChaQVcKDEsFc',
    summary:
      'Routes 81% of pages to the cheap calibrated path (0 reasoning calls) and 19% to selective reasoning/verification. Enforces ECE <= 0.05 per field (or explicit null confidence), 3-pipeline comparison on one test set, harness-gated changes with auto-rollback, and semantic/presence/discrepancy checks.',
    engineeringNote:
      'Router sits after parse. Calibration maps are versioned artifacts keyed to the exact vendor model version. Swapping a slot invalidates calibration until recalibrated.',
    storyCount: 7,
  },
  {
    id: 3,
    code: 'Epic 03',
    title: 'Open Eval Harness + Gated Corpus',
    pillar: 'Pillar 1 · Ships First (Cycles 1–2)',
    primarySurface: 's4-eval-flywheel',
    driveFolderId: '1TXJTt9rp1AjLKbPy8Ug1IvRiR4imeX3e',
    summary:
      'Creates the 48,210-page measured baseline ($0.41/accepted page, 186 exceptions/1,000 pages, 95% CI +-2.4 pts) before any SLA is quoted. Reports 4 separate scores (never combined), calibration curves, tenant-isolated buyer gold-set scoring, legal/security/customer corpus release gates, and internal-only public benchmark comparisons.',
    engineeringNote:
      'Immutable content-hash-addressed corpus snapshots. Held-out splits ensure calibration data never equals evaluation data.',
    storyCount: 6,
  },
  {
    id: 4,
    code: 'Epic 04',
    title: 'Outcome Pricing (Per Accepted Page)',
    pillar: 'Pillar 3 · Commercial Alignment',
    primarySurface: 's6-commercials-partner',
    driveFolderId: '1H0c0xzhhBFDz3hImnREyk1sjkb8atJNI',
    summary:
      'Defines and meters the accepted page (auto-accepted or review-accepted) as the billing unit with 100% invoice reconciliation, guaranteed monthly exception ceilings with automatic Clause 9.3 SLA credits, verifiable monthly buyer improvement reports, and per-customer pilot economics.',
    engineeringNote:
      'Metering service derives accepted-page status directly from queue and router event logs, never entered by hand. Blocks rate-card publication if baseline cost is unmeasured.',
    storyCount: 5,
  },
  {
    id: 5,
    code: 'Epic 05',
    title: 'Version Pinning + Reproducibility',
    pillar: 'Pillar 2 · Governed Records',
    primarySurface: 's5-trust-custody',
    driveFolderId: '1X7DBogctaAhOaigjzGP30GTy4Ww9R7B3',
    summary:
      'Write-once SHA-256 ingestion fingerprint before processing, 4-record append-only provenance chain per extracted value, 1-year exact replay vs. re-execution diff (with retired-pin refusal), deployment model pin registry rejecting floating aliases, and 9-condition vendor terms scorecard.',
    engineeringNote:
      'Distinguishes exact replay of stored records from generative re-execution. Proves custody from receipt, never claiming pre-receipt authenticity.',
    storyCount: 5,
  },
  {
    id: 6,
    code: 'Epic 06',
    title: 'MCP Server + Transparent Dev Surface & Self-Serve Playground',
    pillar: 'Enabler 1 · Distribution & Evaluation Surface',
    primarySurface: 's1-playground',
    driveFolderId: '1JBQxSjjPFUQifihU8D-gV2H1on9Tk-2T',
    summary:
      'Combines the core API/MCP contract (confidence, provenance, review_state in 100% of responses; 6 MCP tools with REST parity; Python/TS SDKs) with the Nov 3, 2026 Self-Serve Evaluation Tier (1,000 free credits, 5 operations, work-email signup, API keys console, proof surfaces, and 24-hour auto-deletion trust guardrails).',
    engineeringNote:
      'REST, SDKs, and MCP share one versioned response envelope. Self-serve manifests carry governed_complete: false; human review and SLAs remain contract-only.',
    storyCount: 8,
  },
  {
    id: 7,
    code: 'Epic 07',
    title: 'SI Partner Network (TCS Lighthouse)',
    pillar: 'Pillar 3 · SI Alignment',
    primarySurface: 's6-commercials-partner',
    driveFolderId: '17mQw4M2Y0MBqFVQlzVKYzC3FtUlCVZh9',
    summary:
      'TCS-led 2027 lighthouse tied to 3 named customer opportunities with dual owners, accepted-page outcome share (15% Yr 1 / 10% Yr 2, 20% 90-day holdback, $150k cap), 10-seat capped certification cohort with practical harness exam, zero-custody partner sandbox, and 6 reusable deployment units reaching production with 0 bespoke code commits.',
    engineeringNote:
      'Benchmarked on ABBYYOne, Pega, Appian, Databricks, and Snowflake partner mechanics, adapted so SI revenue grows with accepted-page outcomes rather than billable review hours.',
    storyCount: 5,
  },
  {
    id: 8,
    code: 'Epic 08',
    title: 'Review Labor Attached (Gated)',
    pillar: 'Pillar 1 / 3 · Bundled Review Operations',
    primarySurface: 's6-commercials-partner',
    driveFolderId: '11_9Xf4R28OJ4CK5FIvgFyyHIIHcjFnpv',
    summary:
      'Verified reviewer-hours inventory blocking any labor-attached quote above 80% capacity, $1.20–$3.00 cost-per-exception band monitor, single bundled per-accepted-page customer invoice (0 reviewer-hour lines), personal My Queue SLA timers, and strict tenant assignment confinement (<5 min revocation).',
    engineeringNote:
      'Gated on verified capacity first—never builds a captive review operation speculatively.',
    storyCount: 4,
  },
  {
    id: 9,
    code: 'Epic 09',
    title: 'Verified Redaction Module (Separate Track)',
    pillar: 'Pillar 2 · Legal & Compliance Track',
    primarySurface: 's5-trust-custody',
    driveFolderId: '1k2CcZWbgjbUdWFCx2iWy6H6Ec7mDqF5S',
    summary:
      'Scope manifest failing closed with RED-SCOPE-04 on unsupported requests, per-category recall >= 99% lower-bound 95% CI on >=300 seeded items, zero-leak file-structure tests across text layers/embedded objects/metadata, automatic regression gate, and per-job report with CI string lint banning "verified destructive redaction".',
    engineeringNote:
      'Runs on a separate service and test track off the router critical path. External claims state measured recall intervals only.',
    storyCount: 5,
  },
  {
    id: 10,
    code: 'Epic 10',
    title: 'Forensics via Partner Bake-Off (Strict Gate)',
    pillar: 'Gated Integration · Base-Rate Disciplined',
    primarySurface: 's5-trust-custody',
    driveFolderId: '11EQD2AzYi5_NYVyJW0lVWHoYQVTjDThO',
    summary:
      'Blind bake-off at realistic 0.5% prevalence across scanned/rescanned/screenshot/compressed variants, pre-signed pass criteria (>=25% precision, <=10 clean docs flagged/1,000) holding integration at WAITS until passed, custody/rival exit gate with 1-config dry-run removal, and screening-only queue signal.',
    engineeringNote:
      'At 96.3% recall, 4% FPR, and 0.5% prevalence, precision is ~11%—which would flood review queues without strict gating.',
    storyCount: 4,
  },
  {
    id: 11,
    code: 'Epic 11',
    title: 'Correction-to-Label Flywheel',
    pillar: 'Pillar 1 · Compounding Loop',
    primarySurface: 's4-eval-flywheel',
    driveFolderId: '1FhIm5dhAZ1i81EsxbRAY1eCMoF1TYOJq',
    summary:
      'Enforces tenant consent at write time (0 non-consenting labels, 30-day revocation purge), captures 7-part labels from 100% of closed reviews with 0 extra reviewer steps, gates batch admission on 5% double-review >=95% agreement (96.8% shown), gates weekly recalibration with 1-click rollback, and proves multi-cycle compounding on a fixed test set.',
    engineeringNote:
      'By default labels feed only eval corpora and router calibration; specialist model training requires explicit contractual permission per Nov 4 architecture v3.',
    storyCount: 5,
  },
  {
    id: 12,
    code: 'Epic 12',
    title: 'Plain-Language Extraction Rules',
    pillar: 'Pillar 1 UX · Zero-Code Rule Authoring',
    primarySurface: 's3-router-rules',
    driveFolderId: '1fQb3WB3CecUqhyPFEtavhyHrDfcNDM6l',
    summary:
      'Compiles plain-English extraction and discrepancy rules into draft versioned schemas for human confirmation (0 lines of code written), blocks activation until gold-set harness run passes critical-error tolerance, enforces consequence classes & exception budgets on every field, and maintains an immutable versioned rule audit log.',
    engineeringNote:
      'Compile step uses a vendor model to produce a pinned config artifact; runtime executes the approved deterministic artifact, never free text.',
    storyCount: 4,
  },
];
