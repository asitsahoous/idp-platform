import { EPICS } from '../data/epicsAndPersonas';
import { storiesForEpic, getStory, STORIES } from '../data/stories';
import { Chip, Card } from '../components/bits';
import { StoryPlayer } from './StoryPlayer';

export function EpicCatalog({
  epicId,
  storyId,
  onSelectEpic,
  onSelectStory,
}: {
  epicId: number;
  storyId: string | null;
  onSelectEpic: (id: number) => void;
  onSelectStory: (id: string) => void;
}) {
  const epic = EPICS.find((e) => e.id === epicId) ?? EPICS[0];
  const stories = storiesForEpic(epic.id);
  const story = storyId ? getStory(storyId) : undefined;
  const counts = EPICS.map((e) => ({ e, n: storiesForEpic(e.id).length }));

  return (
    <div>
      <Card title="PRD coverage · 12 epics · 66 story journeys" subtitle="Folder 08 sequences plus Folder 09 self-serve stories 6.6–6.8. Each story is a clickable multi-screen flow with its acceptance map.">
        <div className="grid-4">
          {counts.map(({ e, n }) => (
            <button
              key={e.id}
              className={`kpi-tile ${e.id === epic.id ? 'teal' : ''}`}
              style={{ textAlign: 'left', cursor: 'pointer' }}
              onClick={() => onSelectEpic(e.id)}
            >
              <div className="kpi-label">{e.code}</div>
              <div className="kpi-value" style={{ fontSize: '1.05rem' }}>
                {n} stories
              </div>
              <div className="kpi-sub">{e.title}</div>
            </button>
          ))}
        </div>
        <p className="card-subtitle">Catalog total {STORIES.length} / expected 66.</p>
      </Card>
      <div className="grid-2">
        <Card title={`${epic.code} · ${epic.title}`} subtitle={epic.pillar} top="navy">
          <p>{epic.summary}</p>
          <p className="card-subtitle">{epic.engineeringNote}</p>
          <table className="data-table">
            <thead>
              <tr>
                <th>Story</th>
                <th>Title</th>
                <th>Screens</th>
                <th>Criteria</th>
              </tr>
            </thead>
            <tbody>
              {stories.map((s) => (
                <tr
                  key={s.id}
                  className={`clickable-row ${storyId === s.id ? 'selected-row' : ''}`}
                  onClick={() => onSelectStory(s.id)}
                >
                  <td>
                    <Chip tone="primary">{s.id}</Chip>
                  </td>
                  <td>{s.title}</td>
                  <td>{s.screens.length}</td>
                  <td>{s.acceptanceCriteria.length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card title={story ? `Journey ${story.id}` : 'Select a story'} top="teal">
          {story ? (
            <StoryPlayer story={story} />
          ) : (
            <p className="card-subtitle">Open any story row to step its sequence.md screens and read the acceptance_map.csv proofs.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
