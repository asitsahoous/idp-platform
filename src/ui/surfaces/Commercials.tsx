import { useState } from 'react';
import { Banner, Card, Chip, Kpi } from '../components/bits';

export function Commercials({ onOpenStory }: { onOpenStory: (id: string) => void }) {
  const [tab, setTab] = useState<'price' | 'labor' | 'partner'>('price');
  const [credit, setCredit] = useState<string | null>(null);
  const [quote, setQuote] = useState<string | null>(null);
  const [signed, setSigned] = useState(false);
  const [seat, setSeat] = useState<string | null>(null);

  return (
    <div>
      <div className="sub-tabs">
        <button className={`sub-tab ${tab === 'price' ? 'active' : ''}`} onClick={() => setTab('price')}>
          Outcome pricing
        </button>
        <button className={`sub-tab ${tab === 'labor' ? 'active' : ''}`} onClick={() => setTab('labor')}>
          Attached labor
        </button>
        <button className={`sub-tab ${tab === 'partner' ? 'active' : ''}`} onClick={() => setTab('partner')}>
          TCS SI portal
        </button>
      </div>
      {tab === 'price' && (
        <>
          <div className="grid-4" style={{ marginBottom: 12 }}>
            <Kpi label="Metering reconciled" value="100%" tone="green" />
            <Kpi label="Invoices unit price" value="$0.55" tone="teal" />
            <Kpi label="Claims row" value="BLOCKED" tone="red" sub="no baseline cost" />
            <Kpi label="Clause 9.3 example" value="$4,820" tone="amber" />
          </div>
          <Card title="Rate card">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Class</th>
                  <th>Measured cost</th>
                  <th>Price</th>
                  <th>Publish</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Invoices</td>
                  <td>$0.41</td>
                  <td>$0.55</td>
                  <td>
                    <Chip tone="green">OK</Chip>
                  </td>
                </tr>
                <tr>
                  <td>Claims</td>
                  <td>—</td>
                  <td>—</td>
                  <td>
                    <Chip tone="red">BLOCKED</Chip>
                  </td>
                </tr>
              </tbody>
            </table>
            <button className="btn btn-primary" onClick={() => setCredit('Ceiling 200/1k vs metered 231/1k → Clause 9.3 credit $4,820. Formula from contract, no manual entry.')}>
              Compute SLA credits
            </button>
            {credit && <div className="status-banner amber">{credit}</div>}
            <p>
              Improvement this cycle attributed to <Chip tone="teal">Platform learning</Chip> (not vendor change or mix
              shift).
            </p>
            <button className="btn btn-sm" onClick={() => onOpenStory('4.1')}>
              4.1
            </button>{' '}
            <button className="btn btn-sm" onClick={() => onOpenStory('4.2')}>
              4.2
            </button>{' '}
            <button className="btn btn-sm" onClick={() => onOpenStory('4.3')}>
              4.3
            </button>
          </Card>
        </>
      )}
      {tab === 'labor' && (
        <>
          <Card title="Verified capacity">
            <p>Invoices 420 reviewer-hours/week (in-house + contracted). Quotes above 80% capacity fail validation. Cost/exception band $1.20–$3.00.</p>
            <button className="btn btn-red" onClick={() => setQuote('Quote at 92% of verified capacity — BLOCKED.')}>
              Submit 92% labor-attached quote
            </button>
            {quote && <div className="status-banner red">{quote}</div>}
          </Card>
          <Card title="Customer invoice · Cycle 4 SLA live">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Line</th>
                  <th>Qty</th>
                  <th>Unit</th>
                  <th>Amount</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Accepted pages · Invoices</td>
                  <td>48,210</td>
                  <td>$0.55 / accepted page</td>
                  <td>$26,515.50</td>
                </tr>
              </tbody>
            </table>
            <Chip tone="green">Reviewer-hour lines: 0</Chip>
            <button className="btn btn-sm" onClick={() => onOpenStory('8.2')}>
              Story 8.2
            </button>
          </Card>
        </>
      )}
      {tab === 'partner' && (
        <>
          <Banner tone="teal">
            TCS Lighthouse 2027 · dual owners on each opportunity · payment on accepted pages, not billable review hours.
          </Banner>
          <div className="grid-3">
            <Kpi label="Named opportunities" value="3" />
            <Kpi label="Outcome share" value="15% / 10%" sub="Yr 1 / Yr 2" tone="teal" />
            <Kpi label="Pilot cap" value="$150k" />
          </div>
          <Card title="Opportunities">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Customer</th>
                  <th>IM owner</th>
                  <th>TCS owner</th>
                  <th>TTP clock</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>TF-ACME-01</td>
                  <td>Acme Trade</td>
                  <td>Elena R.</td>
                  <td>Rajesh I.</td>
                  <td>41 days</td>
                </tr>
                <tr>
                  <td>TF-BMO-02</td>
                  <td>Northshore LC</td>
                  <td>Geoffrey L.</td>
                  <td>Priya S.</td>
                  <td>22 days</td>
                </tr>
                <tr>
                  <td>TF-SED-03</td>
                  <td>Harbor Freight TF</td>
                  <td>Tamil S.</td>
                  <td>Arun M.</td>
                  <td>8 days</td>
                </tr>
              </tbody>
            </table>
            <button className="btn btn-primary" disabled={signed} onClick={() => setSigned(true)}>
              {signed ? 'Terms signed · lighthouse ACTIVE' : 'Sign outcome-share term sheet'}
            </button>
            {!signed && <p className="card-subtitle">Active status BLOCKED until commercial terms are signed. Holdback 20% / 90 days.</p>}
          </Card>
          <Card title="10-seat cohort + 6 deployment units">
            <button className="btn btn-red" onClick={() => setSeat('11th seat refused. Hard cap 10. Academy expansion BLOCKED (1 of 3 repeat deployments).')}>
              Add 11th engineer
            </button>
            {seat && <div className="status-banner red">{seat}</div>}
            <div className="grid-3" style={{ marginTop: 12 }}>
              {[
                'Ingestion & connector pack',
                'Schema pack + eval set',
                'Model config & router pack',
                'Review-queue config',
                'Monitoring & quality-ops',
                'Rollback & reprocessing',
              ].map((u) => (
                <div key={u} className="kpi-tile teal">
                  <div className="kpi-label">Verified</div>
                  <div className="kpi-value" style={{ fontSize: '0.95rem' }}>
                    {u}
                  </div>
                  <div className="kpi-sub">Bespoke commits: 0</div>
                </div>
              ))}
            </div>
            <p>
              Sandbox: 0 custodied customer documents. Exam scored on 4 harness scores, never a composite.{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('7.5')}>
                7.5
              </button>
            </p>
          </Card>
        </>
      )}
    </div>
  );
}
