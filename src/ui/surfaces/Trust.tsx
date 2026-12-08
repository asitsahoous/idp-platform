import { useState } from 'react';
import { Banner, Card, Chip, Kpi } from '../components/bits';

const NODES = [
  { n: 1, title: 'Ingestion SHA-256', body: 'Write-once at receipt. Proves custody from receipt — not pre-receipt authenticity.' },
  { n: 2, title: 'Model inference', body: 'Vendor, model, versioned ID, sampling, prompt/schema/rules, OCR/Docling — 0 blanks.' },
  { n: 3, title: 'Reviewer correction', body: 'R-1042 · Wrong value · $48,210.00 → $48,120.00' },
  { n: 4, title: 'Final acceptance', body: 'review_state=reviewed · accepted page metered.' },
];

export function Trust({ onOpenStory }: { onOpenStory: (id: string) => void }) {
  const [tab, setTab] = useState<'prov' | 'redact' | 'forensics'>('prov');
  const [node, setNode] = useState(0);
  const [tamper, setTamper] = useState<string | null>(null);
  const [replay, setReplay] = useState<'exact' | 'reexec' | null>(null);
  const [scope, setScope] = useState<string | null>(null);
  const [waits, setWaits] = useState(false);

  return (
    <div>
      <div className="sub-tabs">
        <button className={`sub-tab ${tab === 'prov' ? 'active' : ''}`} onClick={() => setTab('prov')}>
          Provenance
        </button>
        <button className={`sub-tab ${tab === 'redact' ? 'active' : ''}`} onClick={() => setTab('redact')}>
          Redaction
        </button>
        <button className={`sub-tab ${tab === 'forensics' ? 'active' : ''}`} onClick={() => setTab('forensics')}>
          Forensics bake-off
        </button>
      </div>
      {tab === 'prov' && (
        <>
          <div className="prov-chain">
            {NODES.map((n, i) => (
              <button
                key={n.n}
                className={`prov-node ${node === i ? 'active' : ''}`}
                onClick={() => setNode(i)}
                style={{ textAlign: 'left' }}
              >
                <Chip tone="teal">{n.n}</Chip>
                <h4>{n.title}</h4>
                <p className="card-subtitle">{n.body}</p>
              </button>
            ))}
          </div>
          <Card title={`Record ${node + 1} · ${NODES[node].title}`}>
            <pre className="code-block">
              {JSON.stringify(
                {
                  hash: 'sha256:8f3a…c21',
                  record: NODES[node].title,
                  append_only: true,
                  honesty: 'custody from receipt, not pre-receipt authenticity',
                },
                null,
                2,
              )}
            </pre>
            <button className="btn btn-primary" onClick={() => setTamper('100 / 100 modified files detected by hash mismatch.')}>
              Run 100-file tamper test
            </button>{' '}
            <button className="btn" onClick={() => setReplay('exact')}>
              Exact replay
            </button>{' '}
            <button className="btn btn-amber" onClick={() => setReplay('reexec')}>
              1-year re-execution
            </button>
            {tamper && <div className="status-banner green">{tamper}</div>}
            {replay === 'exact' && <div className="status-banner teal">Stored record returned. Hash match 100%. No new model call.</div>}
            {replay === 'reexec' && (
              <div className="status-banner red">Refused: pinned version retired. Replay remains available. Silent diffs: 0.</div>
            )}
            <p>
              <button className="btn btn-sm" onClick={() => onOpenStory('5.1')}>
                5.1
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('5.2')}>
                5.2
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('5.3')}>
                5.3
              </button>
            </p>
          </Card>
        </>
      )}
      {tab === 'redact' && (
        <>
          <Card title="Scope manifest">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Category</th>
                  <th>Suite</th>
                  <th>95% CI lower bound</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>SSN</td>
                  <td>v12</td>
                  <td>
                    <Chip tone="green">99.2%</Chip>
                  </td>
                </tr>
                <tr>
                  <td>PAN</td>
                  <td>v12</td>
                  <td>
                    <Chip tone="green">99.4%</Chip>
                  </td>
                </tr>
                <tr>
                  <td>Biometric (out of scope)</td>
                  <td>—</td>
                  <td>
                    <Chip tone="red">RED-SCOPE-04</Chip>
                  </td>
                </tr>
              </tbody>
            </table>
            <button className="btn btn-red" onClick={() => setScope('Request refused. Error RED-SCOPE-04. Never a silent pass-through.')}>
              Request biometric redaction
            </button>
            {scope && <div className="status-banner red">{scope}</div>}
          </Card>
          <div className="grid-3">
            <Kpi label="Text layers" value="0" tone="green" />
            <Kpi label="Embedded objects" value="0" tone="green" />
            <Kpi label="Metadata" value="0" tone="green" />
          </div>
          <p>
            String lint: 0 uses of “verified destructive redaction”. Claims state measured recall only.{' '}
            <button className="btn btn-sm" onClick={() => onOpenStory('9.5')}>
              9.5
            </button>
          </p>
        </>
      )}
      {tab === 'forensics' && (
        <>
          <Banner tone="amber">
            Status <b>WAITS</b>. Precision floor 25% · ≤10 clean docs flagged / 1,000. If none pass, 0 integration code is
            merged.
          </Banner>
          <Card title="Blind scoreboard (self-computed)">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Variant</th>
                  <th>Precision</th>
                  <th>Clean flagged / 1k</th>
                </tr>
              </thead>
              <tbody>
                {['scanned', 'rescanned', 'screenshot', 'compressed'].map((v) => (
                  <tr key={v}>
                    <td>{v}</td>
                    <td>11–19%</td>
                    <td>18</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p>Prevalence 0.5%. Vendor-run figures used: 0. Base-rate math at 4% FPR ≈ 11% precision.</p>
            <button className="btn btn-amber" onClick={() => setWaits(true)}>
              Attempt merge adapter
            </button>
            {waits && <div className="status-banner red">Refused. Status remains WAITS. Merged integration: 0.</div>}
            <p>
              <button className="btn btn-sm" onClick={() => onOpenStory('10.2')}>
                10.2
              </button>{' '}
              <button className="btn btn-sm" onClick={() => onOpenStory('10.3')}>
                10.3
              </button>
            </p>
          </Card>
        </>
      )}
    </div>
  );
}
