import { useMemo, useState } from 'react';
import type { StorySpec } from '../data/epicsAndPersonas';
import { Chip } from '../components/bits';

export function StoryPlayer({ story }: { story: StorySpec }) {
  const [step, setStep] = useState(0);
  const [fired, setFired] = useState<Record<number, boolean>>({});
  const screen = story.screens[step];

  const progress = useMemo(
    () => `${step + 1} / ${story.screens.length}`,
    [step, story.screens.length],
  );

  return (
    <div>
      <div className="card-subtitle" style={{ marginBottom: 8 }}>
        {story.flowTemplate} · Drive story {story.id} · Screen {progress}
      </div>
      <p style={{ marginTop: 0 }}>
        <b>As a</b> {story.personaAsA}, <b>I want</b> {story.iWant}, <b>so that</b> {story.soThat}.
      </p>
      <div className="screen-stepper">
        {story.screens.map((s, i) => (
          <button
            key={s.file}
            className={`screen-step-btn ${i === step ? 'active' : ''}`}
            onClick={() => setStep(i)}
          >
            {i + 1}. {s.file}
          </button>
        ))}
      </div>
      {screen && (
        <div className="screen-frame">
          <div className="screen-frame-bar">
            <span>
              {screen.file} · {screen.title}
            </span>
            <Chip tone="teal">synthetic design data</Chip>
          </div>
          <div className="screen-frame-body">
            <p style={{ marginTop: 0 }}>{screen.narrative}</p>
            {screen.kpis.length > 0 && (
              <div className="grid-4" style={{ marginBottom: 12 }}>
                {screen.kpis.map((k) => (
                  <div key={k.label} className={`kpi-tile ${k.tone ?? ''}`}>
                    <div className="kpi-label">{k.label}</div>
                    <div className="kpi-value" style={{ fontSize: '1.05rem' }}>
                      {k.value}
                    </div>
                  </div>
                ))}
              </div>
            )}
            <button
              className="btn btn-primary"
              onClick={() => setFired((f) => ({ ...f, [step]: true }))}
            >
              {screen.interactiveActionLabel}
            </button>
            {fired[step] ? (
              <div className="status-banner teal" style={{ marginTop: 10, marginBottom: 0 }}>
                {screen.interactiveOutcome}
              </div>
            ) : (
              <p className="card-subtitle">Click the action to record this step’s proof.</p>
            )}
            {screen.codeOrRecordPreview ? (
              <pre className="code-block" style={{ marginTop: 12 }}>
                {screen.codeOrRecordPreview}
              </pre>
            ) : null}
          </div>
        </div>
      )}
      <section className="card card-navy-top">
        <h3 className="card-title">Acceptance map (visible proof)</h3>
        <table className="data-table">
          <thead>
            <tr>
              <th>Criterion</th>
              <th>Screen</th>
              <th>Visible proof</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {story.acceptanceCriteria.map((row) => (
              <tr key={row.criterion + row.screenFile}>
                <td>{row.criterion}</td>
                <td className="mono">{row.screenFile}</td>
                <td>{row.visibleProof}</td>
                <td>
                  <Chip tone="green">{row.status}</Chip>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
