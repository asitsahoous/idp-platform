import { useMemo, useState } from 'react';
import { Banner, Card, Chip } from '../components/bits';

const SAMPLES = {
  invoice: { name: 'acme_invoice_scan.pdf', pages: 6, type: 'invoice', typeConf: 0.98 },
  table: { name: 'quarterly_rates_table.pdf', pages: 3, type: 'rate schedule', typeConf: 0.93 },
  scan: { name: 'field_form_scan.jpg', pages: 2, type: 'field form', typeConf: 0.71 },
  abstain: { name: 'handwritten_note.jpg', pages: 1, type: 'unknown', typeConf: 0.32 },
} as const;

const RATES = { classify: 1, parse: 2, split: 2, extract: 4, deep: 8 } as const;
type SampleKey = keyof typeof SAMPLES;
type Op = keyof typeof RATES;

const FIELDS: Record<SampleKey, { name: string; value: string; conf: number | null; state: string; flag?: boolean }[]> = {
  invoice: [
    { name: 'vendor_name', value: 'Acme Industrial Supply', conf: 0.97, state: 'auto_accepted' },
    { name: 'invoice_total', value: '$48,210.00', conf: 0.61, state: 'pending_review', flag: true },
    { name: 'due_date', value: '2026-11-30', conf: 0.97, state: 'auto_accepted' },
    { name: 'po_number', value: 'PO-88131', conf: 0.88, state: 'auto_accepted' },
  ],
  table: [
    { name: 'table_rows_extracted', value: '48 of 51 rows', conf: 0.9, state: 'auto_accepted' },
    { name: 'row_37_rate', value: 'unreadable cell', conf: null, state: 'abstained', flag: true },
    { name: 'effective_date', value: '2026-10-01', conf: 0.95, state: 'auto_accepted' },
  ],
  scan: [
    { name: 'claimant_name', value: 'R. Okafor', conf: 0.66, state: 'pending_review', flag: true },
    { name: 'date_of_loss', value: '2026-09-14', conf: 0.58, state: 'pending_review', flag: true },
    { name: 'policy_number', value: 'PN-552-901', conf: 0.91, state: 'auto_accepted' },
  ],
  abstain: [
    {
      name: '(no fields)',
      value: 'Pipeline abstained: handwriting confidence below threshold on 82% of the page',
      conf: null,
      state: 'abstained',
      flag: true,
    },
  ],
};

const SNIPPETS = {
  curl: `curl https://api.idp.ironmountain.com/v1/extract \\
  -H "Authorization: Bearer sk-live-9f2c-EXAMPLE-KEY" \\
  -F file=@acme_invoice_scan.pdf

# Response: fields with confidence, provenance,
# review_state, and the execution manifest.`,
  python: `from insight_idp import Client

client = Client(api_key="sk-live-9f2c-EXAMPLE-KEY")
result = client.extract("acme_invoice_scan.pdf")

for f in result.fields:
    print(f.name, f.value, f.confidence, f.review_state)`,
  mcp: `1. Add MCP server: https://mcp.idp.ironmountain.com
2. Authenticate with the same API key.
3. Ask: "Extract this invoice and explain the evidence for invoice_total."

Tools: parse_document · classify_document · split_document ·
extract_with_evidence · check_review_state · retrieve_provenance`,
};

export function Playground({ credits, setCredits }: { credits: number; setCredits: (n: number) => void }) {
  const [sample, setSample] = useState<SampleKey>('invoice');
  const [op, setOp] = useState<Op>('extract');
  const [tab, setTab] = useState<'curl' | 'python' | 'mcp'>('curl');
  const [running, setRunning] = useState(false);
  const [ran, setRan] = useState(false);
  const [uploadNote, setUploadNote] = useState('No file uploaded yet. Prototype keeps files in this browser.');
  const [hl, setHl] = useState<string | null>(null);
  const [parity, setParity] = useState<string | null>(null);
  const pages = SAMPLES[sample].pages;
  const cost = pages * RATES[op];

  const stages = useMemo(() => {
    if (op === 'classify') return ['classify', 'manifest'];
    if (op === 'parse') return ['classify', 'parse', 'manifest'];
    if (op === 'split') return ['classify', 'parse', 'split', 'manifest'];
    return ['classify', 'parse', 'extract', 'manifest'];
  }, [op]);

  function run() {
    if (cost > credits) {
      setParity('Not enough credits. Buy a pack or start a governed bake-off.');
      return;
    }
    setRunning(true);
    window.setTimeout(() => {
      setCredits(credits - cost);
      setRan(true);
      setRunning(false);
    }, 700);
  }

  const manifest = {
    document: SAMPLES[sample].name,
    operation: op,
    tier: 'self-serve',
    credits_charged: ran ? cost : 0,
    stages: {
      classify: stages.includes('classify') ? 'completed' : 'not_executed',
      split: stages.includes('split') ? 'completed' : 'not_executed',
      parse: stages.includes('parse') ? 'completed' : 'not_executed',
      extract: stages.includes('extract') ? 'completed' : 'not_executed',
      review: 'not_applicable (self-serve tier)',
    },
    governed_complete: false,
    retention: 'deleted after 24 hours (free tier)',
    training_use: 'none',
    fields: FIELDS[sample].map((f) => ({
      name: f.name,
      value: f.value,
      confidence: f.conf,
      review_state: f.state,
      provenance: `prov/${SAMPLES[sample].name}/${f.name}`,
    })),
  };

  return (
    <div>
      <Banner tone="amber">
        <div>
          <b>Evaluation tier.</b> Playground files are deleted after 24 hours on the free tier and are never used
          for training. Do not upload PHI, card data, or production customer records — that work belongs on a
          governed contract. This prototype is mocked in the browser; no file leaves the machine.
        </div>
      </Banner>
      <div className="playground-grid">
        <div>
          <Card title="1 · Document" top="teal">
            <label className="drop" style={{ display: 'block', border: '2px dashed #B9C7D9', borderRadius: 10, padding: 18, textAlign: 'center', cursor: 'pointer' }}>
              Click to simulate upload
              <div className="card-subtitle">PDF, PNG, JPG, TIFF · up to 25 pages · 25 MB</div>
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff"
                style={{ display: 'none' }}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (!f) return;
                  setSample('invoice');
                  setUploadNote(`Uploaded: ${f.name} (page count simulated at 6). Results use sample invoice fields, labeled simulated.`);
                }}
              />
            </label>
            <p className="card-subtitle">{uploadNote}</p>
            <h4>Or try a sample, no upload needed</h4>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {(
                [
                  ['invoice', 'Invoice (6 pp)'],
                  ['table', 'Dense table (3 pp)'],
                  ['scan', 'Poor-quality scan (2 pp)'],
                  ['abstain', 'Abstention case (1 p)'],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  className={`btn btn-sm ${sample === key ? 'selected' : ''}`}
                  onClick={() => {
                    setSample(key);
                    setUploadNote(`Sample selected: ${SAMPLES[key].name}. Samples do not consume credits in production; this prototype still meters so the walkthrough can show deduction.`);
                    setRan(false);
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
          </Card>
          <Card title="2 · Operation" top="navy">
            <div className="grid-2">
              {(
                [
                  ['classify', 'Classify', '1 credit / page · document type'],
                  ['parse', 'Parse', '2 credits / page · structure + art_8f31'],
                  ['split', 'Split', '2 credits / page · split points'],
                  ['extract', 'Extract', '4 credits / page · fields + evidence'],
                  ['deep', 'Extract + Deep', '8 credits / page · paid · 14/14 lines'],
                ] as const
              ).map(([key, title, sub]) => (
                <button
                  key={key}
                  className={`btn ${op === key ? 'selected' : ''}`}
                  style={{ flexDirection: 'column', alignItems: 'flex-start' }}
                  onClick={() => {
                    setOp(key);
                    setRan(false);
                  }}
                >
                  <b>{title}</b>
                  <span className="card-subtitle">{sub}</span>
                </button>
              ))}
            </div>
            <button className="btn btn-primary" style={{ width: '100%', marginTop: 12 }} disabled={running} onClick={run}>
              {running ? 'Running on the production API path…' : `Run ${op === 'deep' ? 'extract + deep' : op}`}
            </button>
            <p className="card-subtitle" style={{ textAlign: 'center' }}>
              Cost of this run: {pages} pages × {RATES[op]} credits = {cost} credits · remaining {credits.toLocaleString()}
            </p>
          </Card>
          <Card title="3 · Use it in code or chat">
            <div className="code-block" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>sk-live-9f2c-EXAMPLE-KEY</span>
              <Chip tone="primary">example key · not a secret</Chip>
            </div>
            <div className="sub-tabs" style={{ marginTop: 12 }}>
              {(['curl', 'python', 'mcp'] as const).map((t) => (
                <button key={t} className={`sub-tab ${tab === t ? 'active' : ''}`} onClick={() => setTab(t)}>
                  {t === 'mcp' ? 'MCP / chat client' : t}
                </button>
              ))}
            </div>
            <pre className="code-block">{SNIPPETS[tab]}</pre>
            <button
              className="btn btn-sm"
              style={{ marginTop: 8 }}
              onClick={() => setParity('Parity 100% vs REST. Cross-tenant retrieve_provenance → 403.')}
            >
              Run REST/MCP parity + cross-tenant refusal
            </button>
            {parity ? (
              <div className="status-banner teal" style={{ marginTop: 8, marginBottom: 0 }}>
                {parity}
              </div>
            ) : null}
          </Card>
        </div>
        <div>
          <Card title="Result" top="teal">
            <div className="stage-bar">
              {['classify', 'split', 'parse', 'extract', 'manifest'].map((s) => (
                <div
                  key={s}
                  className={`stage-pill ${ran && stages.includes(s) ? 'done' : ran && s === 'split' && op !== 'split' ? 'skipped' : ''}`}
                >
                  {s}
                </div>
              ))}
            </div>
            {!ran ? (
              <p className="card-subtitle">Pick a document and an operation, then run it. The result shows the source-region overlay, per-field confidence, and review state.</p>
            ) : (
              <>
                <div className="doc-wrap">
                  <div className="doc-canvas">
                    <div className="doc-paper-header">
                      <div>
                        <b>ACME INDUSTRIAL SUPPLY</b>
                        <div className="card-subtitle">
                          Invoice INV-2041 · Page 1 of {pages} · {SAMPLES[sample].name}
                        </div>
                      </div>
                      <Chip tone="navy">
                        {SAMPLES[sample].type} · {SAMPLES[sample].typeConf}
                      </Chip>
                    </div>
                    <div className={`bbox-region ${hl === '1' ? 'highlighted' : ''}`} onClick={() => setHl('1')}>
                      <span className="bbox-num">1</span> Vendor · Acme Industrial Supply
                    </div>
                    <div className={`bbox-region amber ${hl === '2' ? 'highlighted' : ''}`} onClick={() => setHl('2')}>
                      <span className="bbox-num">2</span> Total due · $48,210.00 · pending review
                    </div>
                    <div className={`bbox-region ${hl === '3' ? 'highlighted' : ''}`} onClick={() => setHl('3')}>
                      <span className="bbox-num">3</span> Due date · 2026-11-30
                    </div>
                    {op === 'parse' && <p>Blocks: 42 · Tables: 2 · Parse artifact <b>art_8f31</b> (reusable, no re-parse charge).</p>}
                    {op === 'split' && <p>Split points after pages 2 and 5: invoice, remittance advice, packing slip.</p>}
                    {op === 'deep' && <p>Deep profile: completeness loop ran, <b>14 of 14</b> line items reconciled to the total.</p>}
                  </div>
                </div>
                {(op === 'extract' || op === 'deep') && (
                  <table className="data-table" style={{ marginTop: 12 }}>
                    <thead>
                      <tr>
                        <th>Field</th>
                        <th>Value</th>
                        <th>Confidence</th>
                        <th>Review state</th>
                      </tr>
                    </thead>
                    <tbody>
                      {FIELDS[sample].map((f) => (
                        <tr key={f.name}>
                          <td>
                            <b>{f.name}</b>
                          </td>
                          <td>{f.value}</td>
                          <td>
                            <Chip tone={f.conf === null || (f.conf ?? 1) < 0.75 ? 'amber' : 'green'}>
                              {f.conf === null ? 'null' : String(f.conf)}
                            </Chip>
                          </td>
                          <td>
                            <Chip tone={f.state === 'auto_accepted' ? 'green' : f.state === 'pending_review' ? 'amber' : 'red'}>
                              {f.state.replace('_', ' ')}
                            </Chip>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </>
            )}
          </Card>
          {ran && (
            <Card title="API response (JSON)" subtitle="Self-serve manifest cannot claim governed-complete status.">
              <pre className="code-block">{JSON.stringify(manifest, null, 2)}</pre>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
