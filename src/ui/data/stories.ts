import type { StorySpec, SurfaceId } from './epicsAndPersonas';
import { MORE_STORIES } from './storiesRest';

type T =
  | 'T1 Configuration'
  | 'T2 Queue and review'
  | 'T2 Queue and review support'
  | 'T3 Measurement'
  | 'T4 API and integration'
  | 'T5 Governance';

function story(partial: {
  id: string;
  epicId: number;
  title: string;
  personaAsA: string;
  iWant: string;
  soThat: string;
  flowTemplate: T;
  surfaceId: SurfaceId;
  driveFolderId: string;
  screens: StorySpec['screens'];
  criteria: [string, string, string][];
}): StorySpec {
  const { criteria, ...rest } = partial;
  return {
    ...rest,
    acceptanceCriteria: criteria.map(([criterion, screenFile, visibleProof]) => ({
      criterion,
      screenFile,
      visibleProof,
      status: 'covered',
    })),
  };
}

const E1_E2: StorySpec[] = [
  story({
    id: '1.1',
    epicId: 1,
    title: 'Each proposed value shown beside its source region',
    personaAsA: 'reviewer',
    iWant: 'each proposed value shown beside its source region on the page image',
    soThat: 'I can verify it without searching the document',
    flowTemplate: 'T2 Queue and review',
    surfaceId: 's2-review',
    driveFolderId: '1Fgi2QZhfI_DKlzdmuNncUZ04hGcqkr9O',
    screens: [
      {
        file: '01_queue_entry.png',
        title: 'Invoices queue entry',
        narrative:
          'The reviewer opens the Invoices queue. KPI tiles show 312 open items, 964 resolved today, median review time 38s (p95 94s), and 7 items at SLA risk. Item #4821 is routed LOW_CONFIDENCE.',
        kpis: [
          { label: 'Open', value: '312', tone: 'amber' },
          { label: 'Resolved today', value: '964', tone: 'green' },
          { label: 'Median / p95', value: '38s / 94s', tone: 'navy' },
          { label: 'SLA risk', value: '7', tone: 'red' },
        ],
        interactiveActionLabel: 'Open item #4821',
        interactiveOutcome: 'Workspace loads invoice_total $48,210.00 (conf 0.61 < 0.80) beside page 3.',
      },
      {
        file: '02_review_workspace.png',
        title: 'Review workspace — source region',
        narrative:
          'invoice_total ($48,210.00, conf 0.61) sits beside the page image with a teal source region on page 3. invoice_date carries EXCEPTION: MISSING EVIDENCE because no source region was found. Accept, Edit, and Reject are one action each.',
        kpis: [
          { label: 'Field', value: 'invoice_total' },
          { label: 'Proposed', value: '$48,210.00', tone: 'amber' },
          { label: 'Confidence', value: '0.61 (null if uncalibrated)', tone: 'amber' },
        ],
        interactiveActionLabel: 'Highlight region 1 on page 3',
        interactiveOutcome: 'Teal outline locks onto Total due. invoice_date stays MISSING EVIDENCE.',
      },
      {
        file: '03_correction.png',
        title: 'Edit requires an exception type',
        narrative:
          'The reviewer edits $48,210.00 → $48,120.00. Submit decision stays disabled until one of five exception types is chosen.',
        kpis: [
          { label: 'Edited to', value: '$48,120.00', tone: 'teal' },
          { label: 'Reason required', value: 'Wrong value', tone: 'amber' },
        ],
        interactiveActionLabel: 'Select reason: Wrong value',
        interactiveOutcome: 'Submit decision enables. Proposed value remains visible beside the correction.',
      },
      {
        file: '04_decision_recorded.png',
        title: 'Field-level decision recorded',
        narrative:
          'Decision recorded: accepted $48,120.00, exception Wrong value, reviewer R-1042, timestamp, source region. invoice_date stays open. Queue count 312 → 311. 7-part Label Flywheel capture card appears with 0 extra reviewer steps.',
        kpis: [
          { label: 'Queue open', value: '311', tone: 'teal' },
          { label: 'Reviewer', value: 'R-1042' },
        ],
        interactiveActionLabel: 'Submit decision',
        interactiveOutcome: 'Label flywheel capture card written: field, proposed, corrected, type, region, model pin, reviewer+time.',
        codeOrRecordPreview:
          '{"field":"invoice_total","proposed":"$48,210.00","corrected":"$48,120.00","exception_type":"Wrong value","reviewer_id":"R-1042","source_region":"p3/bbox-1","vendor_model":"gemini-2.0-flash-001"}',
      },
    ],
    criteria: [
      ['100% of fields routed to review display a source region or carry missing evidence', '02_review_workspace.png', 'invoice_total teal region on page 3; invoice_date EXCEPTION: MISSING EVIDENCE'],
      ['Accept / edit / reject in one action, recorded at field level', '04_decision_recorded.png', 'Field-level record: value, type, R-1042, time, region'],
      ['Selecting a field highlights its region', '02_review_workspace.png', 'Teal outline with marker 1 on Total due'],
      ['Edited values require an exception type before submit', '03_correction.png', 'Submit disabled until Wrong value chosen'],
    ],
  }),
  story({
    id: '1.2',
    epicId: 1,
    title: 'Every review item carries reason codes',
    personaAsA: 'reviewer',
    iWant: 'every review item to carry reason codes',
    soThat: 'exceptions are classified the same way every time',
    flowTemplate: 'T2 Queue and review',
    surfaceId: 's2-review',
    driveFolderId: '1T6hBf9qgeGKhTTUF6c9khkw-FeI9xNsO',
    screens: [
      {
        file: '01_type_required.png',
        title: 'Routing reason + five exception types',
        narrative:
          'Every item shows ROUTING REASON: LOW_CONFIDENCE. Changed or rejected fields disable Close until one of five types is chosen: Wrong value, Missing evidence, Omission, Fabrication, Formatting (PRD also lists suspected tampering as a routing type).',
        kpis: [{ label: 'Closed without both codes', value: '0', tone: 'green' }],
        interactiveActionLabel: 'Attempt Close without a type',
        interactiveOutcome: 'Close blocked. Banner: select 1 of 5 exception types.',
      },
      {
        file: '02_distribution.png',
        title: 'Weekly distribution by document type',
        narrative: '100% of closed items carry routing reason + exception type. Weekly chart exports by document type.',
        kpis: [
          { label: 'Wrong value', value: '41%' },
          { label: 'Missing evidence', value: '22%' },
          { label: 'Omission', value: '18%' },
        ],
        interactiveActionLabel: 'Export weekly distribution',
        interactiveOutcome: 'CSV by document type: Invoices, Bills of Lading, Claims.',
      },
    ],
    criteria: [
      ['Each item shows the router routing reason', '01_type_required.png', 'LOW_CONFIDENCE chip on every row'],
      ['Changed/rejected values cannot close without one of five exception types', '01_type_required.png', 'Close disabled until type chosen'],
      ['100% of closed items carry both codes; distribution exports by type', '02_distribution.png', 'Weekly chart + export'],
    ],
  }),
  story({
    id: '1.3',
    epicId: 1,
    title: 'Conflicting reviewer values go to adjudication',
    personaAsA: 'reviewer',
    iWant: 'conflicting reviewer values sent to adjudication',
    soThat: 'no disputed value is accepted by default',
    flowTemplate: 'T2 Queue and review',
    surfaceId: 's2-review',
    driveFolderId: '1uwd-IJmw-IrMQgAXOfFLeGvfJ-VhDnmy',
    screens: [
      {
        file: '01_conflict.png',
        title: 'Blocked conflict banner',
        narrative:
          'Reviewer A (R-1042) entered $48,120.00; Reviewer B (R-1077) entered $48,210.00 for invoice_total. Acceptance is blocked. Routed to adjudicator R-1099.',
        kpis: [{ label: 'Weekly disagreement (invoices)', value: '1.8%', tone: 'amber' }],
        interactiveActionLabel: 'Open adjudication desk',
        interactiveOutcome: 'Both values, both IDs, and source regions stay visible. Accept remains blocked.',
      },
      {
        file: '02_decision.png',
        title: 'Adjudicator selects winning value',
        narrative: 'Adjudicator selects $48,120.00. Store all three reviewer IDs plus the adjudicated value.',
        kpis: [{ label: 'IDs stored', value: 'R-1042 · R-1077 · R-1099', tone: 'teal' }],
        interactiveActionLabel: 'Select winning value $48,120.00',
        interactiveOutcome: 'review_state = adjudicated. Disagreement rate rolls into weekly report.',
        codeOrRecordPreview:
          '{"field":"invoice_total","a":"$48,120.00","b":"$48,210.00","adjudicated":"$48,120.00","reviewers":["R-1042","R-1077","R-1099"]}',
      },
    ],
    criteria: [
      ['Two different values cannot be accepted until a third reviewer adjudicates', '01_conflict.png', 'Blocked banner; routed to R-1099'],
      ['Both values, reviewer IDs, and adjudicated value are stored', '02_decision.png', 'Three IDs + winning value'],
      ['Disagreement rate per document type reported weekly', '02_decision.png', 'Invoices 1.8%'],
    ],
  }),
  story({
    id: '1.4',
    epicId: 1,
    title: 'Review time measured and alarmed per queue',
    personaAsA: 'buyer',
    iWant: 'median and p95 review time measured and alarmed per queue',
    soThat: 'I can hold review cost inside the budget',
    flowTemplate: 'T3 Measurement',
    surfaceId: 's2-review',
    driveFolderId: '1nph0eAZvQ9Ok5arcllLhzjfSVhidE2p9',
    screens: [
      {
        file: '01_review_times.png',
        title: 'Open-to-submit timing rule',
        narrative: 'Time runs from item open to submit. Idle gaps >120s are excluded. Median 38s, p95 94s, refreshed hourly.',
        kpis: [
          { label: 'Median', value: '38s', tone: 'green' },
          { label: 'p95', value: '94s', tone: 'amber' },
        ],
        interactiveActionLabel: 'Show timing tooltip',
        interactiveOutcome: 'Rule: open-to-submit; idle gaps >120s excluded.',
      },
      {
        file: '02_sla_alert.png',
        title: '15-minute p95 breach alert',
        narrative: 'Configurable SLA per queue. Alert fires within 15 minutes of rolling p95 breach (shown at 11-min latency). 7 items at SLA risk.',
        kpis: [{ label: 'Alert latency', value: '11 min', tone: 'red' }],
        interactiveActionLabel: 'Acknowledge SLA banner',
        interactiveOutcome: 'Banner remains until rolling p95 is back under target.',
      },
    ],
    criteria: [
      ['Time from open to submit; idle gaps >120s excluded', '01_review_times.png', 'Rule tooltip on median/p95 tiles'],
      ['Median and p95 per queue/doc type, hourly refresh', '01_review_times.png', 'Invoices 38s / 94s'],
      ['Alert within 15 minutes of rolling p95 breach', '02_sla_alert.png', '11-min latency banner'],
    ],
  }),
  story({
    id: '1.5',
    epicId: 1,
    title: 'Five core metrics instrumented from day one',
    personaAsA: 'buyer',
    iWant: 'the five core metrics instrumented from day one',
    soThat: 'cost per accepted page is computed, not estimated',
    flowTemplate: 'T3 Measurement',
    surfaceId: 's4-eval-flywheel',
    driveFolderId: '1xqUy4ZTI-HDEdBVOP5wMHsSZWJ8QELSa',
    screens: [
      {
        file: '01_five_metrics.png',
        title: 'Five core metrics dashboard',
        narrative:
          '% accepted without intervention 81.4%, % routed to review 18.6%, critical escapes from 2% blind re-review with 95% CI, median/p95 review time, total cost/accepted page $0.41 across 48,210 baseline pages.',
        kpis: [
          { label: 'STP', value: '81.4%', tone: 'teal' },
          { label: 'To review', value: '18.6%', tone: 'amber' },
          { label: 'Cost / accepted page', value: '$0.41', tone: 'navy' },
        ],
        interactiveActionLabel: 'Filter by document type',
        interactiveOutcome: 'Invoices / Trade Finance / Claims tiles recompute independently. No combined score.',
      },
      {
        file: '02_proof.png',
        title: 'Recompute from raw event logs',
        narrative: 'Recomputing all five from raw event logs + stored vendor-price versions matches the dashboard with zero variance.',
        kpis: [{ label: 'Variance', value: '0.000', tone: 'green' }],
        interactiveActionLabel: 'Recompute from raw event logs',
        interactiveOutcome: 'Proof: 0 variance vs stored vendor-price versions. Sample size and 95% CI shown on escapes.',
      },
    ],
    criteria: [
      ['Dashboard shows all five metrics by type, project, customer', '01_five_metrics.png', 'Five KPI tiles; no composite'],
      ['Recompute from raw logs matches exactly', '02_proof.png', '0 variance'],
      ['Critical escapes via 2% blind re-review with sample size and 95% CI', '02_proof.png', 'n and CI displayed'],
    ],
  }),
  story({
    id: '1.6',
    epicId: 1,
    title: 'Queue enablement blocked without baseline and router',
    personaAsA: 'engineer',
    iWant: 'queue enablement blocked until a baseline and a router exist',
    soThat: 'the queue does not flood and its benefit can be shown',
    flowTemplate: 'T1 Configuration',
    surfaceId: 's2-review',
    driveFolderId: '1QDemnqsF9xTAdXNVM7b_Y-yi7xJnDwkz',
    screens: [
      {
        file: '01_blocked.png',
        title: 'Enable queue — validation fail',
        narrative: 'Enabling Claims review queue fails: no baseline report ID and no router version attached. Budget alert would fire at 231 vs 220 per 1,000 pages.',
        kpis: [{ label: 'Gate', value: 'BLOCKED', tone: 'red' }],
        interactiveActionLabel: 'Try Enable queue (Claims)',
        interactiveOutcome: 'Validation error: attach baseline report ID + router version.',
      },
      {
        file: '02_pilot_acceptance.png',
        title: 'Pilot acceptance banner',
        narrative: 'Invoices queue enabled with BL-3.1-INV and router v14. Pilot banner: lower cost/accepted page or higher STP with no increase in critical escapes.',
        kpis: [{ label: 'Attached', value: 'BL-3.1-INV · router v14', tone: 'green' }],
        interactiveActionLabel: 'Enable Invoices queue',
        interactiveOutcome: 'Enabled. Budget 220/1,000; current 186/1,000.',
      },
    ],
    criteria: [
      ['Enable fails without baseline report ID and router version', '01_blocked.png', 'Claims BLOCKED'],
      ['Alert when % routed exceeds budget', '01_blocked.png', '231 vs 220 / 1,000'],
      ['Pilot acceptance vs baseline with no increase in escapes', '02_pilot_acceptance.png', 'Banner checks cost or STP'],
    ],
  }),
  story({
    id: '1.7',
    epicId: 1,
    title: 'Presence-check exception with the checked region',
    personaAsA: 'reviewer',
    iWant: 'presence-check exceptions shown with the expected mark and the region the model checked',
    soThat: 'I can settle whether a signature or stamp is there without hunting the file',
    flowTemplate: 'T2 Queue and review',
    surfaceId: 's2-review',
    driveFolderId: '1WHKWPM0B_-tl2LviufuHQgLh3ZTmuVIA',
    screens: [
      {
        file: '01_presence_exception.png',
        title: 'Signature region · null confidence',
        narrative:
          'Bill of Lading BL-4419. Expected mark: shipper signature on page 1. Teal highlight of the region checked. Model call present with confidence null (uncalibrated). Presence only — never authenticity.',
        kpis: [
          { label: 'Confidence', value: 'null', tone: 'red' },
          { label: 'Page', value: '1' },
        ],
        interactiveActionLabel: 'Confirm present',
        interactiveOutcome: 'Decision recorded with R-1042. Confirm absent and Escalate remain available.',
      },
    ],
    criteria: [
      ['Shows doc type, expected mark, required page, present/absent call + confidence', '01_presence_exception.png', 'BoL signature p1, conf null'],
      ['Page image highlights the checked region; 1-click confirm present/absent/escalate', '01_presence_exception.png', 'Teal region + three actions'],
    ],
  }),
  story({
    id: '1.8',
    epicId: 1,
    title: 'Discrepancy exception with both values side by side',
    personaAsA: 'reviewer',
    iWant: 'discrepancy exceptions grouped by file with conflicting values side by side',
    soThat: 'I can resolve or confirm each discrepancy without reopening the source documents',
    flowTemplate: 'T2 Queue and review',
    surfaceId: 's2-review',
    driveFolderId: '1OCqmqQG2Hm2Yi2OSgIh3RI0wl4gZbTFH',
    screens: [
      {
        file: '01_discrepancy_exception.png',
        title: 'Invoice vs PO · rule DISC-INV-04',
        narrative:
          'Fired rule DISC-INV-04 v3: invoice_total vs po_amount. Invoice $48,210.00 (p3) vs PO $48,120.00 (p1). Actions: Accept A, Accept B, Enter corrected value, Confirm discrepancy as real.',
        kpis: [{ label: 'Rule', value: 'DISC-INV-04 v3', tone: 'amber' }],
        interactiveActionLabel: 'Confirm discrepancy as real',
        interactiveOutcome: 'Ships as discrepancy note. Unresolved discrepancies listed in the delivery manifest.',
      },
    ],
    criteria: [
      ['Shows fired rule, both values, both source regions', '01_discrepancy_exception.png', 'Side-by-side Invoice vs PO'],
      ['Accept either, enter corrected, or confirm as real', '01_discrepancy_exception.png', 'Four actions'],
      ['Unresolved listed in delivery manifest', '01_discrepancy_exception.png', 'Manifest note'],
    ],
  }),

  story({
    id: '2.1',
    epicId: 2,
    title: 'Each page routed to a cheap or expensive path by an explicit decision',
    personaAsA: 'engineer',
    iWant: 'each page routed to a cheap or expensive path by an explicit decision',
    soThat: 'reasoning models run only where needed',
    flowTemplate: 'T1 Configuration',
    surfaceId: 's3-router-rules',
    driveFolderId: '1J4MvlTBbIQQ1LfAG7uS2MxZbf99cVJI-',
    screens: [
      {
        file: '01_router_overview.png',
        title: 'Router v14 at a glance',
        narrative: '81% cheap path, 19% reasoning/verification, 0 reasoning calls on cheap pages, checked every harness run. Cheap slot Gemini 2.0 Flash; expensive slot Claude 4 Sonnet. Config-only.',
        kpis: [
          { label: 'Cheap path', value: '81%', tone: 'teal' },
          { label: 'Reasoning on cheap', value: '0', tone: 'green' },
        ],
        interactiveActionLabel: 'Open per-page decision record',
        interactiveOutcome: 'Every page: path, reason, router version.',
      },
      {
        file: '02_decision_record.png',
        title: 'Per-page decision table',
        narrative: 'Page 3 flagged uncertain and consequential → 100% routed to review with evidence. Router v14 pinned.',
        kpis: [{ label: 'Page 3', value: 'REVIEW + evidence', tone: 'amber' }],
        interactiveActionLabel: 'Inspect page 3 evidence',
        interactiveOutcome: 'Source region attached; no silent drop.',
      },
      {
        file: '03_config_change.png',
        title: 'Slot swap is config + harness',
        narrative: 'Swap cheap slot Gemini → Nova. Calibration Invalidation Alert: affected fields route 100% to review until recalibrated. Gold-set harness gate required before promotion. Code change: 0.',
        kpis: [{ label: 'Code written', value: '0 lines', tone: 'navy' }],
        interactiveActionLabel: 'Swap cheap slot → Amazon Nova',
        interactiveOutcome: 'Alert: calibration invalid. Promotion blocked until gold-set harness pass.',
      },
    ],
    criteria: [
      ['Every page records path, reason, router version', '02_decision_record.png', 'Decision table'],
      ['Zero reasoning calls on cheap pages, checked every harness run', '01_router_overview.png', 'KPI 0'],
      ['Uncertain+consequential pages reach review with evidence', '02_decision_record.png', 'Page 3 banner'],
      ['Slot swap = config + harness, no code change', '03_config_change.png', '0 lines of code'],
    ],
  }),
  story({
    id: '2.2',
    epicId: 2,
    title: 'Calibrated confidence per field, or no confidence at all',
    personaAsA: 'engineer',
    iWant: 'calibrated confidence per field or no confidence at all',
    soThat: 'thresholds mean what they say',
    flowTemplate: 'T2 Queue and review support',
    surfaceId: 's3-router-rules',
    driveFolderId: '1hO1wK8S29c_pCjqMHo99j_b-mctsZraA',
    screens: [
      {
        file: '01_calibration_status.png',
        title: 'ECE table per field',
        narrative: 'Held-out ECE must be ≤ 0.05. invoice_total ECE 0.041 pass; row_37_rate ECE 0.11 fail → confidence null and route to review. Overhead +6% (≤10%).',
        kpis: [
          { label: 'ECE gate', value: '≤ 0.05', tone: 'navy' },
          { label: 'Overhead', value: '+6%', tone: 'teal' },
        ],
        interactiveActionLabel: 'Show failing fields',
        interactiveOutcome: 'Failing fields emit null. CI API contract test blocks uncalibrated scores.',
      },
      {
        file: '02_slot_change.png',
        title: 'Slot change invalidates calibration',
        narrative: 'Changing a model slot invalidates calibration and routes 100% of affected fields to review until recalibrated.',
        kpis: [{ label: 'Affected fields to review', value: '100%', tone: 'red' }],
        interactiveActionLabel: 'Confirm invalidation',
        interactiveOutcome: 'Promotion still blocked. Recalibration job queued.',
      },
    ],
    criteria: [
      ['ECE ≤ 0.05 per field that carries confidence', '01_calibration_status.png', 'Per-field ECE table'],
      ['Failing fields return null and route to review', '01_calibration_status.png', 'row_37_rate null'],
      ['Slot change invalidates calibration', '02_slot_change.png', '100% to review'],
      ['Calibration overhead ≤ 10%', '01_calibration_status.png', '+6% shown'],
    ],
  }),
  story({
    id: '2.3',
    epicId: 2,
    title: 'Three pipelines compared on one test set',
    personaAsA: 'buyer',
    iWant: 'current, cheap single-pass, and hybrid verification compared on one test set',
    soThat: 'the router ships only if it wins on the north star',
    flowTemplate: 'T3 Measurement',
    surfaceId: 's3-router-rules',
    driveFolderId: '1IBN2NO47DiWqESjq06qhlEd81uSJQ3_i',
    screens: [
      {
        file: '01_comparison.png',
        title: 'Three-pipeline matrix',
        narrative: 'Current 1.00x vs cheap single-pass vs hybrid across exception rate, critical escapes, token spend, cost/accepted page. No combined score.',
        kpis: [
          { label: 'Current', value: '1.00x' },
          { label: 'Hybrid', value: '0.87x', tone: 'green' },
        ],
        interactiveActionLabel: 'Highlight hybrid row',
        interactiveOutcome: 'Hybrid cost ratio 0.87; escapes not significantly higher at 95% CI.',
      },
      {
        file: '02_promotion_gate.png',
        title: 'Promotion gate',
        narrative: 'Promote only if cost ratio < 1.0 and no statistically significant increase in critical escapes at 95% confidence.',
        kpis: [{ label: 'Gate', value: 'PASS', tone: 'green' }],
        interactiveActionLabel: 'Attempt promote cheap-only',
        interactiveOutcome: 'BLOCKED: escapes up at 95% CI even though cost ratio 0.72.',
      },
    ],
    criteria: [
      ['Harness covers current, cheap single-pass, hybrid on one set', '01_comparison.png', 'Four columns, three rows'],
      ['Cost as ratio to current; no absolute target', '01_comparison.png', '1.00x / 0.72x / 0.87x'],
      ['Promote only if ratio < 1.0 and escapes not up at 95%', '02_promotion_gate.png', 'Cheap-only blocked'],
    ],
  }),
  story({
    id: '2.4',
    epicId: 2,
    title: 'Every change gated, with rollback and a fallback',
    personaAsA: 'engineer',
    iWant: 'every model, prompt or config change gated by the same evaluation, with rollback',
    soThat: 'a vendor update cannot silently degrade quality',
    flowTemplate: 'T5 Governance',
    surfaceId: 's3-router-rules',
    driveFolderId: '10VPPfWh5c9U4BtDd8_7vgd9SbSl8nSDV',
    screens: [
      {
        file: '01_change_gate.png',
        title: 'No gold-set run → blocked',
        narrative: 'Any model/prompt/config change without a gold-set harness run is blocked from production.',
        kpis: [{ label: 'Ungated change', value: 'BLOCKED', tone: 'red' }],
        interactiveActionLabel: 'Submit prompt tweak without harness',
        interactiveOutcome: 'Blocked. Attach gold-set run ID.',
      },
      {
        file: '02_rollback.png',
        title: 'Staging regression auto-rollback',
        narrative: 'Seeded staging regression triggers automatic rollback with zero manual steps.',
        kpis: [{ label: 'Manual steps', value: '0', tone: 'green' }],
        interactiveActionLabel: 'Simulate seeded regression',
        interactiveOutcome: 'Auto-rollback to previous pin. Alert to ML-208.',
      },
      {
        file: '03_fallback.png',
        title: 'Deterministic OCR + Docling fallback',
        narrative: 'Fallback: OCR + Docling → 100% human review, 0 generative calls. Monthly test exercised.',
        kpis: [{ label: 'Generative calls', value: '0', tone: 'navy' }],
        interactiveActionLabel: 'Toggle deterministic fallback',
        interactiveOutcome: 'All pages park in review. No vendor model invoked.',
      },
    ],
    criteria: [
      ['Blocks production change without gold-set harness', '01_change_gate.png', 'BLOCKED'],
      ['Seeded staging regression auto-rollbacks', '02_rollback.png', '0 manual steps'],
      ['Deterministic fallback OCR+Docling, 0 generative calls', '03_fallback.png', 'Monthly test'],
    ],
  }),
  story({
    id: '2.5',
    epicId: 2,
    title: 'Semantic consistency checks feeding the router',
    personaAsA: 'engineer',
    iWant: 'semantic consistency checks feeding the router',
    soThat: 'internally inconsistent pages reach review without a forensics vendor',
    flowTemplate: 'T2 Queue and review support',
    surfaceId: 's3-router-rules',
    driveFolderId: '1FPkm_JlXDFB8hk7BBpI4coExMZPacFFK',
    screens: [
      {
        file: '01_checks.png',
        title: 'Per-doc-type consistency checks',
        narrative: 'Each check emits a reason code, precision %, and false flags per 1,000 pages. Flagged pages route to review.',
        kpis: [{ label: 'Precision floor', value: '25%', tone: 'navy' }],
        interactiveActionLabel: 'Inspect totals-vs-lines check',
        interactiveOutcome: 'Precision 41%. False flags 6.2 / 1,000.',
      },
      {
        file: '02_precision_floor.png',
        title: 'Below 25% → disable by config',
        narrative: 'A check below the 25% precision floor is disabled by a gated config change alone.',
        kpis: [{ label: 'Stamp-date check', value: '18% → DISABLED', tone: 'red' }],
        interactiveActionLabel: 'Disable stamp-date check',
        interactiveOutcome: 'Disabled by config. No code change. Harness gate still required.',
      },
    ],
    criteria: [
      ['Checks per document type with reason codes', '01_checks.png', 'Table of checks'],
      ['Precision and false flags / 1,000 reported', '01_checks.png', '6.2 / 1,000'],
      ['Below 25% precision disabled by config alone', '02_precision_floor.png', 'DISABLED'],
    ],
  }),
  story({
    id: '2.6',
    epicId: 2,
    title: 'Presence checks declared and measured per document type',
    personaAsA: 'buyer',
    iWant: 'signature and stamp presence as a standard check in selective verification',
    soThat: 'every required mark is reported with calibrated confidence instead of verified by hand',
    flowTemplate: 'T2 Queue and review support',
    surfaceId: 's3-router-rules',
    driveFolderId: '1dT_WTW2S4ZTsMr0QjUpTEB9IMj_X0J_g',
    screens: [
      {
        file: '01_declared_checks.png',
        title: 'Declared marks and pages',
        narrative: 'BoL: shipper signature page 1; notary stamp page 2. Presence only — never authenticity.',
        kpis: [{ label: 'Authenticity claim', value: 'none', tone: 'navy' }],
        interactiveActionLabel: 'Open presence results',
        interactiveOutcome: 'Uncalibrated checks return null and route to review.',
      },
      {
        file: '02_presence_results.png',
        title: 'Harness precision and false flags',
        narrative: 'Precision and false flags per 1,000 pages. Uncalibrated → null confidence.',
        kpis: [{ label: 'Signature precision', value: '88%', tone: 'green' }],
        interactiveActionLabel: 'View null-confidence rows',
        interactiveOutcome: 'Uncalibrated notary check: conf null → review.',
      },
    ],
    criteria: [
      ['Declares required marks and pages; presence only', '01_declared_checks.png', 'No authenticity claim'],
      ['Uncalibrated checks return null and route to review', '02_presence_results.png', 'null chip'],
    ],
  }),
  story({
    id: '2.7',
    epicId: 2,
    title: 'Discrepancy rules in a versioned config',
    personaAsA: 'engineer',
    iWant: 'versioned business rules evaluated across fields and documents in the same file',
    soThat: 'inconsistent values are flagged as discrepancies before delivery',
    flowTemplate: 'T1 Configuration',
    surfaceId: 's3-router-rules',
    driveFolderId: '1OQUcbWwPFh0Ge_41Pm3nforL7WIMIvGU',
    screens: [
      {
        file: '01_rule_book.png',
        title: 'Versioned rule book',
        narrative: 'Per-workflow rule book, gated by harness runs. Example: invoice_total must equal po_amount.',
        kpis: [{ label: 'Active version', value: 'v3', tone: 'navy' }],
        interactiveActionLabel: 'Open discrepancy record',
        interactiveOutcome: 'Rule ID/version, both values, both regions attached to extraction + delivery export.',
      },
      {
        file: '02_discrepancy_record.png',
        title: 'Discrepancy record',
        narrative: 'Failure emits a discrepancy record attached to the extraction and delivery export.',
        kpis: [{ label: 'Rule', value: 'DISC-INV-04 v3' }],
        interactiveActionLabel: 'Attach to delivery manifest',
        interactiveOutcome: 'Customer receives the note with indexed values.',
        codeOrRecordPreview:
          '{"rule_id":"DISC-INV-04","version":"v3","left":{"field":"invoice_total","value":"$48,210.00","region":"p3"},"right":{"field":"po_amount","value":"$48,120.00","region":"p1"}}',
      },
    ],
    criteria: [
      ['Versioned rules, harness-gated like any config', '01_rule_book.png', 'v3 pinned'],
      ['Failure emits record with both values and regions', '02_discrepancy_record.png', 'JSON attached'],
    ],
  }),
];

export const STORIES: StorySpec[] = [...E1_E2, ...MORE_STORIES];

export function storiesForEpic(epicId: number): StorySpec[] {
  return STORIES.filter((s) => s.epicId === epicId);
}

export function getStory(id: string): StorySpec | undefined {
  return STORIES.find((s) => s.id === id);
}

