import { useState } from 'react';
import { Banner, Card, Chip, Kpi } from '../components/bits';

const RULE_TEXT =
  'The invoice total must equal the PO amount. If they differ, raise a discrepancy and route invoice_total to review.';

export function RouterRules({ onOpenStory }: { onOpenStory: (id: string) => void }) {
  const [tab, setTab] = useState<'router' | 'rules' | 'pins'>('router');
  const [slot, setSlot] = useState('gemini-2.0-flash-001');
  const [invalid, setInvalid] = useState(false);
  const [fallback, setFallback] = useState(false);
  const [compiled, setCompiled] = useState(false);
  const [activateMsg, setActivateMsg] = useState<string | null>(null);
  const [rollback, setRollback] = useState(false);

  return (
    <div>
      <div className="sub-tabs">
        <button className={`sub-tab ${tab === 'router' ? 'active' : ''}`} onClick={() => setTab('router')}>
          Calibrated router
        </button>
        <button className={`sub-tab ${tab === 'rules' ? 'active' : ''}`} onClick={() => setTab('rules')}>
          Plain-language rules
        </button>
        <button className={`sub-tab ${tab === 'pins' ? 'active' : ''}`} onClick={() => setTab('pins')}>
          Pins & vendor scorecard
        </button>
      </div>
      {tab === 'router' && (
        <>
          <div className="grid-4" style={{ marginBottom: 12 }}>
            <Kpi label="Cheap path" value="81%" tone="teal" />
            <Kpi label="Reasoning path" value="19%" tone="amber" />
            <Kpi label="Reasoning on cheap" value="0" tone="green" sub="checked every harness run" />
            <Kpi label="Router" value="v14" />
          </div>
          {invalid && (
            <Banner tone="amber">
              Calibration invalid after slot swap. 100% of affected fields route to review until recalibrated. Promotion
              blocked until gold-set harness pass. Code written: 0 lines.
            </Banner>
          )}
          {fallback && (
            <Banner tone="navy">
              Deterministic fallback ON: OCR + Docling → 100% human review · 0 generative calls.
            </Banner>
          )}
          <Card title="Model slot swapper" extra={<Chip tone="navy">config only</Chip>}>
            <p>
              Cheap slot currently <b>{slot}</b>. Expensive slot: claude-sonnet-4-20250514.
            </p>
            <select value={slot} onChange={(e) => setSlot(e.target.value)}>
              <option>gemini-2.0-flash-001</option>
              <option>claude-sonnet-4-20250514</option>
              <option>gpt-4.1-2025-04-14</option>
              <option>amazon-nova-pro-v1:0</option>
            </select>{' '}
            <button
              className="btn btn-amber"
              onClick={() => {
                setInvalid(true);
              }}
            >
              Apply slot swap
            </button>
            <button className="btn" onClick={() => setFallback(!fallback)}>
              Toggle OCR+Docling fallback
            </button>
            <button className="btn" onClick={() => setRollback(true)}>
              Simulate staging regression
            </button>
            {rollback && <div className="status-banner green">Auto-rollback to previous pin. Manual steps: 0.</div>}
            <p>
              <button className="btn btn-sm" onClick={() => onOpenStory('2.1')}>
                2.1
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('2.2')}>
                2.2
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('2.4')}>
                2.4
              </button>
            </p>
          </Card>
          <Card title="3-pipeline comparison · promotion gate">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Pipeline</th>
                  <th>Exception / 1k</th>
                  <th>Critical escapes</th>
                  <th>Cost ratio</th>
                  <th>Promote?</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Current</td>
                  <td>186</td>
                  <td>baseline</td>
                  <td>1.00x</td>
                  <td>—</td>
                </tr>
                <tr>
                  <td>Cheap single-pass</td>
                  <td>241</td>
                  <td>up at 95% CI</td>
                  <td>0.72x</td>
                  <td>
                    <Chip tone="red">BLOCKED</Chip>
                  </td>
                </tr>
                <tr>
                  <td>Hybrid verification</td>
                  <td>164</td>
                  <td>not significant</td>
                  <td>0.87x</td>
                  <td>
                    <Chip tone="green">PASS</Chip>
                  </td>
                </tr>
              </tbody>
            </table>
            <button className="btn btn-sm" onClick={() => onOpenStory('2.3')}>
              Story 2.3
            </button>
          </Card>
        </>
      )}
      {tab === 'rules' && (
        <>
          <Card title="Compile plain language → draft config" top="teal">
            <textarea defaultValue={RULE_TEXT} rows={3} style={{ width: '100%' }} />
            <button className="btn btn-primary" onClick={() => setCompiled(true)}>
              Compile to draft config
            </button>
            <Chip>Code written so far: 0 lines</Chip>
            {compiled && (
              <>
                <pre className="code-block">{`{
  "rule": "DISC-INV-04",
  "version": "v4-DRAFT",
  "class": "Critical",
  "budget_per_1000": 5,
  "fields": ["invoice_total", "po_amount"],
  "action": "discrepancy+review"
}`}</pre>
                <Banner tone="red">
                  Harness activation gate: critical-error rate 0.9% exceeds tolerance 0.5%. Activate stays disabled.
                </Banner>
                <button className="btn btn-red" onClick={() => setActivateMsg('BLOCKED: attach gold-set run and meet 0.5% tolerance.')}>
                  Activate rule
                </button>
                {activateMsg && <div className="status-banner red">{activateMsg}</div>}
              </>
            )}
            <p>
              <button className="btn btn-sm" onClick={() => onOpenStory('12.1')}>
                12.1
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('12.2')}>
                12.2
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('12.3')}>
                12.3
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('12.4')}>
                12.4
              </button>
            </p>
          </Card>
          <Card title="Consequence class fixtures">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Field</th>
                  <th>Class</th>
                  <th>Budget / 1k</th>
                  <th>Routing effect</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>invoice_total</td>
                  <td>
                    <Chip tone="red">Critical</Chip>
                  </td>
                  <td>5</td>
                  <td>Uncertain pages → review</td>
                </tr>
                <tr>
                  <td>contract_clause</td>
                  <td>
                    <Chip tone="red">Critical (omission)</Chip>
                  </td>
                  <td>3</td>
                  <td>Tighter budget, more review</td>
                </tr>
              </tbody>
            </table>
          </Card>
        </>
      )}
      {tab === 'pins' && (
        <>
          <Card title="Model pin registry">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Identifier</th>
                  <th>Status</th>
                  <th>Alert</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>gemini-2.0-flash-001</td>
                  <td>
                    <Chip tone="green">PINNED</Chip>
                  </td>
                  <td>—</td>
                </tr>
                <tr>
                  <td>gemini-latest</td>
                  <td>
                    <Chip tone="red">UNPINNABLE</Chip>
                  </td>
                  <td>Floating alias · reproducibility not offered</td>
                </tr>
                <tr>
                  <td>claude-3-opus-20240229</td>
                  <td>
                    <Chip tone="amber">PINNED</Chip>
                  </td>
                  <td>54 days to retirement</td>
                </tr>
              </tbody>
            </table>
            <button className="btn btn-sm" onClick={() => onOpenStory('5.4')}>
              Story 5.4
            </button>
          </Card>
          <Card title="9-condition vendor scorecard">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vendor</th>
                  <th>Conditions met</th>
                  <th>Governed status</th>
                </tr>
              </thead>
              <tbody>
                {['Gemini', 'Claude', 'OpenAI', 'Amazon Nova'].map((v) => (
                  <tr key={v}>
                    <td>{v}</td>
                    <td>9 / 9</td>
                    <td>
                      <Chip tone="green">ELIGIBLE</Chip>
                    </td>
                  </tr>
                ))}
                <tr>
                  <td>Vendor X (unmet deprecation policy)</td>
                  <td>8 / 9</td>
                  <td>
                    <Chip tone="red">EXCLUDED</Chip>
                  </td>
                </tr>
              </tbody>
            </table>
            <button className="btn btn-sm" onClick={() => onOpenStory('5.5')}>
              Story 5.5
            </button>
          </Card>
        </>
      )}
    </div>
  );
}
