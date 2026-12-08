import { useState } from 'react';
import { Banner, Card, Chip, Kpi } from '../components/bits';

type Archetype = 'field' | 'adjudicate' | 'presence' | 'discrepancy' | 'tamper';

const QUEUE = [
  { id: '#4821', type: 'Invoice', reason: 'LOW_CONFIDENCE', sla: '04:12', arch: 'field' as Archetype, title: 'INV-2041 invoice_total 0.61' },
  { id: '#4828', type: 'Invoice', reason: 'DISCREPANCY', sla: '11:40', arch: 'adjudicate' as Archetype, title: 'Conflict R-1042 vs R-1077' },
  { id: '#4419', type: 'Bill of Lading', reason: 'PRESENCE_CHECK', sla: '18:02', arch: 'presence' as Archetype, title: 'Shipper signature p1' },
  { id: '#4902', type: 'Invoice vs PO', reason: 'DISCREPANCY', sla: '22:15', arch: 'discrepancy' as Archetype, title: 'DISC-INV-04 totals' },
  { id: '#5011', type: 'Inbound scan', reason: 'SUSPECTED_TAMPERING', sla: '02:08', arch: 'tamper' as Archetype, title: 'No ingestion hash' },
];

const REASONS = ['Wrong value', 'Missing evidence', 'Omission', 'Fabrication', 'Formatting'] as const;

export function Review({ onOpenStory }: { onOpenStory: (id: string) => void }) {
  const [myQueue, setMyQueue] = useState(false);
  const [item, setItem] = useState<(typeof QUEUE)[0]>(QUEUE[0]);
  const [edit, setEdit] = useState(false);
  const [value, setValue] = useState('$48,210.00');
  const [reason, setReason] = useState<string>('');
  const [submitted, setSubmitted] = useState(false);
  const [openCount, setOpenCount] = useState(312);
  const [presence, setPresence] = useState<string | null>(null);
  const [adj, setAdj] = useState<string | null>(null);
  const [disc, setDisc] = useState<string | null>(null);
  const [tamper, setTamper] = useState<string | null>(null);
  const [hl, setHl] = useState('2');

  const canSubmit = edit && reason.length > 0 && !submitted;

  return (
    <div>
      <Banner tone="red">
        <div>
          <b>SLA risk.</b> 7 items at p95 breach risk. Alert fired at 11-minute latency (15-minute budget). Timing rule:
          open-to-submit, idle gaps &gt;120s excluded.
        </div>
        <button className="btn btn-sm" onClick={() => onOpenStory('1.4')}>
          Story 1.4
        </button>
      </Banner>
      <div className="grid-5" style={{ marginBottom: 12 }}>
        <Kpi label="Open items" value={String(openCount)} tone="amber" />
        <Kpi label="Resolved today" value="964" tone="green" />
        <Kpi label="Median / p95" value="38s / 94s" sub="hourly refresh" />
        <Kpi label="SLA risk" value="7" tone="red" />
        <Kpi label="My median" value="36s" tone="teal" sub="R-1042" />
      </div>
      <div className="review-grid">
        <div>
          <Card
            title="Review queues"
            extra={
              <button className={`btn btn-sm ${myQueue ? 'selected' : ''}`} onClick={() => setMyQueue(!myQueue)}>
                My Queue
              </button>
            }
          >
            <div className="sub-tabs">
              {['Invoices', 'Trade Finance / BoL', 'Claims'].map((q, i) => (
                <span key={q} className={`sub-tab ${i === 0 ? 'active' : ''}`}>
                  {q}
                </span>
              ))}
            </div>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Item</th>
                  <th>Reason</th>
                  <th>SLA</th>
                </tr>
              </thead>
              <tbody>
                {QUEUE.filter((r) => !myQueue || r.id !== '#5011').map((r) => (
                  <tr
                    key={r.id}
                    className={`clickable-row ${item.id === r.id ? 'selected-row' : ''}`}
                    onClick={() => {
                      setItem(r);
                      setEdit(false);
                      setSubmitted(false);
                      setReason('');
                      setValue('$48,210.00');
                    }}
                  >
                    <td>
                      <b>{r.id}</b>
                      <div className="card-subtitle">
                        {r.type} · {r.title}
                      </div>
                    </td>
                    <td>
                      <Chip tone="primary">{r.reason}</Chip>
                    </td>
                    <td>
                      <Chip tone={r.sla.startsWith('02') || r.sla.startsWith('04') ? 'red' : 'amber'}>{r.sla}</Chip>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="card-subtitle">Five exception archetypes — click a row, then complete the workspace action.</p>
          </Card>
        </div>
        <div>
          {item.arch === 'field' && (
            <Card title="Standard field review · #4821" top="amber" extra={<Chip tone="amber">LOW_CONFIDENCE</Chip>}>
              <div className="grid-2">
                <div className="doc-wrap">
                  <div className="doc-canvas">
                    <div className="doc-paper-header">
                      <b>INV-2041 · page 3</b>
                      <Chip>threshold 0.80</Chip>
                    </div>
                    <div className={`bbox-region ${hl === '1' ? 'highlighted' : ''}`} onClick={() => setHl('1')}>
                      <span className="bbox-num">1</span> Vendor
                    </div>
                    <div className={`bbox-region amber ${hl === '2' ? 'highlighted' : ''}`} onClick={() => setHl('2')}>
                      <span className="bbox-num">2</span> Total due {value}
                    </div>
                    <p className="card-subtitle">invoice_date · EXCEPTION: MISSING EVIDENCE (no source region).</p>
                  </div>
                </div>
                <div>
                  <p>
                    <b>invoice_total</b> proposed $48,210.00 · conf 0.61
                  </p>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <button className="btn btn-teal" disabled={submitted}>
                      Accept
                    </button>
                    <button className="btn btn-amber" onClick={() => setEdit(true)} disabled={submitted}>
                      Edit
                    </button>
                    <button className="btn btn-red" disabled={submitted}>
                      Reject
                    </button>
                  </div>
                  {edit && (
                    <div style={{ marginTop: 10 }}>
                      <input value={value} onChange={(e) => setValue(e.target.value)} />
                      <div className="sub-tabs" style={{ border: 0 }}>
                        {REASONS.map((r) => (
                          <button key={r} className={`sub-tab ${reason === r ? 'active' : ''}`} onClick={() => setReason(r)}>
                            {r}
                          </button>
                        ))}
                      </div>
                      <button
                        className="btn btn-primary"
                        disabled={!canSubmit}
                        onClick={() => {
                          setSubmitted(true);
                          setOpenCount((n) => n - 1);
                        }}
                      >
                        Submit decision
                      </button>
                      {!reason && <p className="card-subtitle">Submit disabled until one of five exception types is selected.</p>}
                    </div>
                  )}
                  {submitted && (
                    <div className="status-banner green" style={{ marginTop: 10 }}>
                      Recorded $48,120.00 · Wrong value · R-1042. Queue 312→{openCount}. 7-part label captured with 0 extra
                      steps.
                      <div>
                        <button className="btn btn-sm" onClick={() => onOpenStory('1.1')}>
                          Story 1.1 sequence
                        </button>{' '}
                        <button className="btn btn-sm" onClick={() => onOpenStory('11.2')}>
                          Story 11.2 label
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </Card>
          )}
          {item.arch === 'adjudicate' && (
            <Card title="Adjudication conflict · #4828" top="red">
              <Banner tone="red">Acceptance blocked. Reviewer A $48,120.00 (R-1042) vs B $48,210.00 (R-1077). Adjudicator R-1099.</Banner>
              <div className="grid-2">
                <div className="card">A · $48,120.00 · R-1042</div>
                <div className="card">B · $48,210.00 · R-1077</div>
              </div>
              <button className="btn btn-primary" onClick={() => setAdj('$48,120.00')}>
                Select winning value $48,120.00
              </button>
              {adj && (
                <div className="status-banner green">
                  Adjudicated {adj}. IDs stored: R-1042 · R-1077 · R-1099. review_state=adjudicated.
                  <button className="btn btn-sm" onClick={() => onOpenStory('1.3')}>
                    Story 1.3
                  </button>
                </div>
              )}
            </Card>
          )}
          {item.arch === 'presence' && (
            <Card title="Presence check · BL-4419" top="teal">
              <p>Expected mark: shipper signature · page 1. Model call: present · confidence <Chip tone="red">null</Chip> (uncalibrated). Presence only — never authenticity.</p>
              <div className="bbox-region highlighted">
                <span className="bbox-num">1</span> Signature region checked
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="btn btn-teal" onClick={() => setPresence('present')}>
                  Confirm present
                </button>
                <button className="btn btn-amber" onClick={() => setPresence('absent')}>
                  Confirm absent
                </button>
                <button className="btn btn-red" onClick={() => setPresence('escalate')}>
                  Escalate
                </button>
              </div>
              {presence && (
                <div className="status-banner teal">
                  Recorded {presence} with R-1042.{' '}
                  <button className="btn btn-sm" onClick={() => onOpenStory('1.7')}>
                    Story 1.7
                  </button>
                </div>
              )}
            </Card>
          )}
          {item.arch === 'discrepancy' && (
            <Card title="Cross-document discrepancy · DISC-INV-04 v3" top="amber">
              <div className="grid-2">
                <div className="card card-amber-top">
                  Invoice total $48,210.00 · p3
                </div>
                <div className="card card-teal-top">PO amount $48,120.00 · p1</div>
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button className="btn" onClick={() => setDisc('Accept A')}>
                  Accept A
                </button>
                <button className="btn" onClick={() => setDisc('Accept B')}>
                  Accept B
                </button>
                <button className="btn" onClick={() => setDisc('Corrected')}>
                  Enter corrected value
                </button>
                <button className="btn btn-amber" onClick={() => setDisc('Confirmed real')}>
                  Confirm discrepancy as real
                </button>
              </div>
              {disc && (
                <div className="status-banner amber">
                  {disc}. Unresolved items list on the delivery manifest.{' '}
                  <button className="btn btn-sm" onClick={() => onOpenStory('1.8')}>
                    Story 1.8
                  </button>
                </div>
              )}
            </Card>
          )}
          {item.arch === 'tamper' && (
            <Card title="Suspected tampering · screening only" top="red">
              <Banner tone="amber">
                Screening score — never a verdict. Invoked only for inbound docs without an ingestion hash. Off by default
                per tenant. Weekly 6.1 / 1,000 flagged · 71% dismissed.
              </Banner>
              <p>Vendor authenticity score 0.22 · reason codes: COMPRESSION_STACK, FONT_RESAMPLE.</p>
              <button className="btn" onClick={() => setTamper('dismissed')}>
                Dismiss flag
              </button>{' '}
              <button className="btn btn-red" onClick={() => setTamper('escalated')}>
                Confirm and escalate
              </button>
              {tamper && (
                <div className="status-banner green">
                  Disposition {tamper}. Score did not change acceptance.{' '}
                  <button className="btn btn-sm" onClick={() => onOpenStory('10.4')}>
                    Story 10.4
                  </button>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
