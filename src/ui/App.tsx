import { useEffect, useMemo, useState } from 'react';
import { EPICS, PERSONAS, SURFACES, type PersonaId, type SurfaceId } from './data/epicsAndPersonas';
import { STORIES, getStory } from './data/stories';
import { Chip } from './components/bits';
import { Playground } from './surfaces/Playground';
import { Review } from './surfaces/Review';
import { RouterRules } from './surfaces/RouterRules';
import { EvalFlywheel } from './surfaces/EvalFlywheel';
import { Trust } from './surfaces/Trust';
import { Commercials } from './surfaces/Commercials';
import { EpicCatalog } from './surfaces/EpicCatalog';

interface Route {
  surface: SurfaceId;
  epicId: number;
  storyId: string | null;
}

function parseHash(): Route {
  const h = window.location.hash.replace(/^#/, '') || '/s1';
  const parts = h.split('/').filter(Boolean);
  if (parts[0] === 'epics') {
    const epicId = Number(parts[1] || '1') || 1;
    const storyId = parts[2] ?? null;
    return { surface: 'epics-catalog', epicId, storyId };
  }
  const map: Record<string, SurfaceId> = {
    s1: 's1-playground',
    s2: 's2-review',
    s3: 's3-router-rules',
    s4: 's4-eval-flywheel',
    s5: 's5-trust-custody',
    s6: 's6-commercials-partner',
  };
  return { surface: map[parts[0]] ?? 's1-playground', epicId: 1, storyId: null };
}

function writeHash(r: Route) {
  if (r.surface === 'epics-catalog') {
    const s = r.storyId ? `/epics/${r.epicId}/${r.storyId}` : `/epics/${r.epicId}`;
    window.location.hash = s;
    return;
  }
  const map: Record<SurfaceId, string> = {
    's1-playground': '/s1',
    's2-review': '/s2',
    's3-router-rules': '/s3',
    's4-eval-flywheel': '/s4',
    's5-trust-custody': '/s5',
    's6-commercials-partner': '/s6',
    'epics-catalog': '/epics/1',
  };
  window.location.hash = map[r.surface];
}

export function App() {
  const [route, setRoute] = useState<Route>(parseHash);
  const [persona, setPersona] = useState<PersonaId>('developer');
  const [credits, setCredits] = useState(1000);

  useEffect(() => {
    const onHash = () => setRoute(parseHash());
    window.addEventListener('hashchange', onHash);
    if (!window.location.hash) writeHash({ surface: 's1-playground', epicId: 1, storyId: null });
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const personaSpec = PERSONAS.find((p) => p.id === persona)!;
  const surface = SURFACES.find((s) => s.id === route.surface)!;

  function goSurface(id: SurfaceId) {
    const next: Route = { surface: id, epicId: route.epicId, storyId: null };
    if (id === 'epics-catalog') next.epicId = 1;
    writeHash(next);
  }

  function openStory(id: string) {
    const st = getStory(id);
    if (!st) return;
    writeHash({ surface: 'epics-catalog', epicId: st.epicId, storyId: st.id });
  }

  const recommended = personaSpec.recommendedSurface;

  const coverage = useMemo(() => {
    return EPICS.map((e) => ({
      id: e.id,
      n: STORIES.filter((s) => s.epicId === e.id).length,
      expect: e.storyCount,
    }));
  }, []);

  return (
    <div>
      <header className="app-header">
        <div className="header-top-row">
          <div className="brand-cluster">
            <div className="brand-mark">IM</div>
            <div>
              <h1 className="brand-title">
                Iron Mountain <span>InSight DXP</span> · IDP 2027
              </h1>
              <p className="brand-subtitle">UI-only prototype · mocked data · nothing hides its status</p>
            </div>
          </div>
          <div className="header-controls">
            <label className="persona-switcher">
              <span>Persona</span>
              <select
                className="persona-select"
                value={persona}
                onChange={(e) => {
                  const id = e.target.value as PersonaId;
                  setPersona(id);
                  const p = PERSONAS.find((x) => x.id === id)!;
                  goSurface(p.recommendedSurface);
                }}
              >
                {PERSONAS.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <span className="header-pill">
              Credits <b>{credits.toLocaleString()}</b> / 1,000
            </span>
            <span className="header-pill">
              Stories <b>{STORIES.length}</b> / 66
            </span>
          </div>
        </div>
      </header>
      <nav className="surface-nav" aria-label="Surfaces">
        {SURFACES.map((s) => (
          <button
            key={s.id}
            className={`surface-tab ${route.surface === s.id ? 'active' : ''} ${s.id === recommended ? 'recommended' : ''}`}
            onClick={() => goSurface(s.id)}
          >
            <span className="surface-num">{s.num}</span>
            {s.shortTitle}
          </button>
        ))}
      </nav>
      <div className="epic-bar">
        <span className="epic-bar-label">Epics</span>
        {EPICS.map((e) => (
          <button
            key={e.id}
            className={`epic-pill ${route.surface === 'epics-catalog' && route.epicId === e.id ? 'active' : ''}`}
            onClick={() => writeHash({ surface: 'epics-catalog', epicId: e.id, storyId: null })}
          >
            {e.code.replace('Epic 0', 'E').replace('Epic ', 'E')}
          </button>
        ))}
      </div>
      <div className="persona-strip">
        <div className="persona-strip-left">
          <Chip tone="navy">{personaSpec.activeUserBadge}</Chip>
          <span>{personaSpec.summary}</span>
        </div>
        <div className="persona-strip-right">Covers {personaSpec.epicsCovered}</div>
      </div>
      <main className="main-container">
        <div className="surface-epic-strip">
          <div>
            <b>{surface.fullTitle}</b>
            <div className="card-subtitle">{surface.description}</div>
          </div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {surface.epicIds.map((id) => (
              <button key={id} className="btn btn-sm" onClick={() => writeHash({ surface: 'epics-catalog', epicId: id, storyId: null })}>
                Epic {id}
              </button>
            ))}
          </div>
        </div>
        {route.surface === 's1-playground' && <Playground credits={credits} setCredits={setCredits} />}
        {route.surface === 's2-review' && <Review onOpenStory={openStory} />}
        {route.surface === 's3-router-rules' && <RouterRules onOpenStory={openStory} />}
        {route.surface === 's4-eval-flywheel' && <EvalFlywheel onOpenStory={openStory} />}
        {route.surface === 's5-trust-custody' && <Trust onOpenStory={openStory} />}
        {route.surface === 's6-commercials-partner' && <Commercials onOpenStory={openStory} />}
        {route.surface === 'epics-catalog' && (
          <EpicCatalog
            epicId={route.epicId}
            storyId={route.storyId}
            onSelectEpic={(id) => writeHash({ surface: 'epics-catalog', epicId: id, storyId: null })}
            onSelectStory={(id) => {
              const st = getStory(id);
              if (st) writeHash({ surface: 'epics-catalog', epicId: st.epicId, storyId: st.id });
            }}
          />
        )}
        <p className="card-subtitle" style={{ marginTop: 24 }}>
          Coverage {coverage.map((c) => `E${c.id}:${c.n}/${c.expect}`).join(' · ')} · Prototype for design review · all
          figures synthetic from the IDP 2027 brief.
        </p>
      </main>
    </div>
  );
}
