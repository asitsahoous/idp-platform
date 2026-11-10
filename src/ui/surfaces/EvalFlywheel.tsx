import { useState } from 'react';
import { Banner, Card, Chip, Kpi } from '../components/bits';

export function EvalFlywheel({ onOpenStory }: { onOpenStory: (id: string) => void }) {
  const [tab, setTab] = useState<'metrics' | 'scores' | 'cal' | 'fly'>('metrics');
  const [variance, setVariance] = useState<string | null>(null);
  const [admit, setAdmit] = useState(false);
  const [rolled, setRolled] = useState(false);

  return (
    <div>
      <div className="sub-tabs">
        {[
          ['metrics', 'Five core metrics'],
          ['scores', 'Four harness scores'],
          ['cal', 'Calibration'],
          ['fly', 'Label flywheel'],
        ].map(([id, label]) => (
          <button key={id} className={`sub-tab ${tab === id ? 'active' : ''}`} onClick={() => setTab(id as typeof tab)}>
            {label}
          </button>
        ))}
      </div>
      {tab === 'metrics' && (
        <>
          <div className="grid-5" style={{ marginBottom: 12 }}>
            <Kpi label="% accepted w/o intervention" value="81.4%" tone="teal" />
            <Kpi label="% routed to review" value="18.6%" tone="amber" />
            <Kpi label="Critical escapes" value="0.12%" sub="2% blind sample · 95% CI" tone="green" />
            <Kpi label="Median / p95" value="38s / 94s" />
            <Kpi label="Cost / accepted page" value="$0.41" sub="48,210 pages" />
          </div>
          <Card title="Baseline BL-3.1-INV">
            <p>186 exceptions / 1,000 pages · gold sample CI half-width ±2.4 pts (≤ 3). Re-score stored outputs — 0 new model calls.</p>
            <button className="btn btn-primary" onClick={() => setVariance('Recomputed from raw event logs + vendor-price versions. Variance 0.000.')}>
              Recompute from raw event logs
            </button>
            {variance && <div className="status-banner green">{variance}</div>}
            <p>
              <button className="btn btn-sm" onClick={() => onOpenStory('1.5')}>
                1.5
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('3.1')}>
                3.1
              </button>
            </p>
          </Card>
        </>
      )}
      {tab === 'scores' && (
        <>
          <Banner tone="red">
            <b>No composite score exists.</b> Four scores are reported separately so one average cannot hide a failure mode.
          </Banner>
          <div className="grid-4">
            <Kpi label="Field correctness" value="94.1%" tone="teal" />
            <Kpi label="Source grounding" value="97.2%" tone="green" />
            <Kpi label="Document completeness" value="91.8%" tone="amber" />
            <Kpi label="Downstream decision" value="96.0%" tone="teal" />
          </div>
          <Card title="Omission vs fabrication (not combined)">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Doc type</th>
                  <th>Omission</th>
                  <th>Fabrication</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Invoices</td>
                  <td>1.1%</td>
                  <td>0.3%</td>
                </tr>
                <tr>
                  <td>Bills of Lading</td>
                  <td>0.8%</td>
                  <td>0.2%</td>
                </tr>
              </tbody>
            </table>
            <button className="btn btn-sm" onClick={() => onOpenStory('3.2')}>
              Story 3.2
            </button>
          </Card>
        </>
      )}
      {tab === 'cal' && (
        <Card title="Reliability diagram (schematic)">
          <svg viewBox="0 0 240 160" width="100%" height="180">
            <rect width="240" height="160" fill="#F8FAFC" />
            <line x1="20" y1="140" x2="220" y2="20" stroke="#94A3B8" strokeDasharray="4 4" />
            <polyline points="20,138 60,118 100,92 140,70 180,42 220,24" fill="none" stroke="#0E9B8B" strokeWidth="3" />
            <text x="24" y="16" fontSize="11" fill="#0F2440">
              ECE invoice_total 0.041 ≤ 0.05
            </text>
          </svg>
          <p>Abstention precision 93% · wrong-without-abstention 0.7%. Second pipeline plugs in with 0 harness code changes.</p>
          <button className="btn btn-sm" onClick={() => onOpenStory('3.3')}>
            Story 3.3
          </button>
        </Card>
      )}
      {tab === 'fly' && (
        <>
          <div className="grid-4" style={{ marginBottom: 12 }}>
            <Kpi label="Non-consenting labels" value="0" tone="green" />
            <Kpi label="Double-review agreement" value="96.8%" sub="floor 95%" tone="teal" />
            <Kpi label="Label yield / 1k" value="212" />
            <Kpi label="Model weights" value="unchanged" />
          </div>
          <Card title="Batch admission + weekly candidate">
            <button className="btn btn-primary" onClick={() => setAdmit(true)}>
              Admit batch (5% double-review)
            </button>{' '}
            <button className="btn btn-amber" onClick={() => setRolled(true)}>
              1-click rollback calibration
            </button>
            {admit && <div className="status-banner green">Admitted. Unresolved disagreements excluded.</div>}
            {rolled && <div className="status-banner teal">Previous calibration map restored. Weights never altered.</div>}
            <p>
              Compounding on a fixed test set: cost/page and review % drop across cycles after each admitted batch.{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('11.5')}>
                11.5
              </button>
            </p>
          </Card>
        </>
      )}
    </div>
  );
}
