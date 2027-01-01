import { useState } from 'react';
import { AnalysedGoal, CascadeKpi, GoalAnalysis, LinkStrength } from '../../contexts/AnalysisContext';
import { KPI_LABELS } from '../../lib/cascade';
import { LINK_LABELS, plural } from '../../lib/scoring';

/** The same colours wherever a link strength is drawn. Each also has a symbol and a word. */
export const LINK_FILL: Record<LinkStrength, string> = { direct: '#0D9488', partial: '#F59E0B', none: '#CBD5E1' };
/** More goals, darker blue. The number is always printed in the cell. */
const SHADES = ['#93B4F5', '#5B8DEF', '#2563EB', '#1E3A8A'];
const MOST_TEAMS = 8;
const OTHER = 'Other teams';
const UNKNOWN = 'Not stated';

export interface Kpi {
  id: string;
  name: string;
  perspective: string;
}

interface Hit {
  goal: AnalysedGoal;
  person: GoalAnalysis;
  team: string;
  strength: LinkStrength;
}

type Chosen = { kpi: string; team: string | null };

const personName = (a: GoalAnalysis) => a.employeeContext?.employeeName || a.fileName;
const teamOf = (a: GoalAnalysis) => a.employeeContext?.department?.trim() || UNKNOWN;

/** Every KPI with the goals behind it, then the teams those goals come from. */
export function StrategyMap({ kpis, people, owners, onOpenPerson }: {
  kpis: Kpi[];
  people: GoalAnalysis[];
  /** Ownership by KPI ID. Empty when the goals file does not record who owns what. */
  owners: Map<string, CascadeKpi['status']>;
  onOpenPerson: (documentId: string) => void;
}) {
  const [chosen, setChosen] = useState<Chosen | null>(null);

  // Keep the biggest teams as columns, and add the rest together so that nothing is lost
  const sizes = new Map<string, number>();
  people.forEach((p) => sizes.set(teamOf(p), (sizes.get(teamOf(p)) ?? 0) + 1));
  const bySize = [...sizes.keys()].sort((a, b) => sizes.get(b)! - sizes.get(a)! || a.localeCompare(b));
  const shownTeams = bySize.length > MOST_TEAMS ? new Set(bySize.slice(0, MOST_TEAMS - 1)) : new Set(bySize);
  const columnOf = (p: GoalAnalysis) => (shownTeams.has(teamOf(p)) ? teamOf(p) : OTHER);
  const teams = [...[...shownTeams].sort((a, b) => a.localeCompare(b)), ...(shownTeams.size < bySize.length ? [OTHER] : [])];

  const hits = new Map<string, Hit[]>(kpis.map((k) => [k.id, []]));
  for (const person of people) {
    for (const goal of person.goals) {
      for (const link of goal.links) {
        hits.get(link.itemId)?.push({ goal, person, team: columnOf(person), strength: link.strength });
      }
    }
  }
  const longest = Math.max(1, ...[...hits.values()].map((h) => h.length));
  const inCell = (kpi: string, team: string) => hits.get(kpi)!.filter((h) => h.team === team).length;
  const busiest = Math.max(1, ...kpis.flatMap((k) => teams.map((t) => inCell(k.id, t))));
  // One goal is always the palest shade, and the busiest cell the darkest
  const shade = (count: number) => (busiest > 1 ? Math.round(((SHADES.length - 1) * (count - 1)) / (busiest - 1)) : 0);

  const empty = kpis.filter((k) => hits.get(k.id)!.length === 0).length;
  const choose = (next: Chosen) =>
    setChosen((now) => (now && now.kpi === next.kpi && now.team === next.team ? null : next));
  const details = (team: boolean) => {
    if (!chosen || !hits.has(chosen.kpi) || (chosen.team !== null) !== team) return null;
    return (
      <Details
        kpi={kpis.find((k) => k.id === chosen.kpi)!}
        team={chosen.team}
        hits={hits.get(chosen.kpi)!.filter((h) => chosen.team === null || h.team === chosen.team)}
        onOpenPerson={onOpenPerson}
        onClose={() => setChosen(null)}
      />
    );
  };

  return (
    <>
      <section className="bg-white rounded-lg shadow-sm border border-slate-200 p-6" data-testid="strategy-map">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
          <h3 className="text-lg font-semibold text-slate-900">Goals behind each KPI</h3>
          <Legend strengths={['direct', 'partial']} />
        </div>
        <p className="text-sm text-slate-600 mt-1 mb-4">
          {empty ? `${plural(empty, 'KPI has', 'KPIs have')} no goals behind ${empty === 1 ? 'it' : 'them'}. ` : 'Every KPI has at least one goal. '}
          Choose a KPI to see its goals.
        </p>
        <div>
          {kpis.map((kpi, i) => {
            const found = hits.get(kpi.id)!;
            const count = (s: LinkStrength) => found.filter((h) => h.strength === s).length;
            const owner = owners.get(kpi.id);
            const first = i === 0 || kpis[i - 1].perspective !== kpi.perspective;
            const isChosen = chosen?.kpi === kpi.id && chosen.team === null;
            return (
              <div key={kpi.id}>
                {first && <h4 className="text-sm font-medium text-slate-600 mt-4 mb-1">{kpi.perspective}</h4>}
                <button
                  type="button"
                  onClick={() => choose({ kpi: kpi.id, team: null })}
                  aria-expanded={isChosen}
                  className={`group relative w-full text-left grid grid-cols-1 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] items-center gap-x-4 gap-y-1 px-2 -mx-2 py-1.5 rounded-lg transition-colors hover:bg-slate-50 ${
                    isChosen ? 'bg-brand-subtle' : ''}`}
                >
                  <span className="text-sm text-slate-900">
                    <span className="font-mono text-xs text-slate-500 mr-2">{kpi.id}</span>
                    {kpi.name}
                    {owner && owner !== 'owned' && owner !== 'role_not_recorded' && owner !== 'untouched' && (
                      <span className="block sm:inline sm:ml-2 text-xs text-slate-600">
                        <span aria-hidden="true">{KPI_LABELS[owner].symbol} </span>{KPI_LABELS[owner].label}
                      </span>
                    )}
                  </span>
                  <span className="flex items-center gap-2 min-h-[20px]">
                    {found.length > 0 ? (
                      <>
                        <span aria-hidden="true" className="flex gap-0.5 h-4" style={{ width: `${(88 * found.length) / longest}%` }}>
                          {(['direct', 'partial'] as const).filter((s) => count(s)).map((s, n, drawn) => (
                            <span
                              key={s}
                              className={n === drawn.length - 1 ? 'rounded-r' : ''}
                              style={{ background: LINK_FILL[s], flexGrow: count(s), flexBasis: 0, minWidth: 4 }}
                            />
                          ))}
                        </span>
                        <span className="text-sm text-slate-900 tabular-nums">{found.length}</span>
                      </>
                    ) : <span className="text-sm text-slate-600"><span aria-hidden="true">○ </span>No goals yet</span>}
                  </span>
                  {found.length > 0 && (
                    <Tip>{count('direct')} direct, {count('partial')} partial, from {plural(new Set(found.map((h) => h.person.documentId)).size, 'person', 'people')}</Tip>
                  )}
                </button>
                {isChosen && details(false)}
              </div>
            );
          })}
        </div>
      </section>

      {teams.length > 1 && (
        <section className="bg-white rounded-lg shadow-sm border border-slate-200 p-6" data-testid="team-map">
          <h3 className="text-lg font-semibold text-slate-900">Which teams serve which KPI</h3>
          <p className="text-sm text-slate-600 mt-1 mb-4">
            The number of goals linked to each KPI. Darker means more. An empty cell may be fine: not every team serves every KPI.
          </p>
          <div className="relative overflow-x-auto">
            <table className="w-full text-sm border-separate" style={{ borderSpacing: 2 }}>
              <thead>
                <tr>
                  <th scope="col" className="text-left font-medium text-slate-600 pr-4 pb-1 min-w-[10rem]">KPI</th>
                  {teams.map((team) => (
                    <th key={team} scope="col" className="font-medium text-slate-600 px-1 pb-1 align-bottom min-w-[4.5rem] max-w-[8rem]">{team}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {kpis.map((kpi) => (
                  <tr key={kpi.id}>
                    <th scope="row" className="text-left font-normal text-slate-900 pr-4 py-1">
                      <span className="font-mono text-xs text-slate-500 mr-2">{kpi.id}</span>{kpi.name}
                    </th>
                    {teams.map((team) => {
                      const count = inCell(kpi.id, team);
                      const isChosen = chosen?.kpi === kpi.id && chosen.team === team;
                      if (!count) return <td key={team} className="bg-slate-50 rounded"><span className="sr-only">0</span></td>;
                      return (
                        <td key={team} className="p-0">
                          <button
                            type="button"
                            onClick={() => choose({ kpi: kpi.id, team })}
                            aria-expanded={isChosen}
                            aria-label={`${kpi.name}, ${team}: ${plural(count, 'goal')}`}
                            title={`${kpi.name}, ${team}: ${plural(count, 'goal')}`}
                            className={`w-full h-9 rounded tabular-nums font-medium hover:opacity-90 ${isChosen ? 'ring-2 ring-slate-900' : ''}`}
                            style={{ background: SHADES[shade(count)], color: shade(count) < 2 ? '#0F172A' : '#FFFFFF' }}
                          >
                            {count}
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {details(true)}
        </section>
      )}
    </>
  );
}

export function Legend({ strengths }: { strengths: LinkStrength[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-700">
      {strengths.map((s) => (
        <li key={s} className="flex items-center gap-1.5">
          <span aria-hidden="true" className="w-3 h-3 rounded-sm" style={{ background: LINK_FILL[s] }} />
          {LINK_LABELS[s].label}
        </li>
      ))}
    </ul>
  );
}

function Tip({ children }: { children: React.ReactNode }) {
  return (
    <span
      role="tooltip"
      className="hidden sm:block absolute right-2 -top-7 z-10 px-2 py-1 rounded bg-slate-900 text-white text-xs whitespace-nowrap opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100 transition-opacity pointer-events-none"
    >
      {children}
    </span>
  );
}

function Details({ kpi, team, hits, onOpenPerson, onClose }: {
  kpi: Kpi; team: string | null; hits: Hit[]; onOpenPerson: (documentId: string) => void; onClose: () => void;
}) {
  const [limit, setLimit] = useState(8);
  return (
    <div className="my-3 bg-slate-50 border border-slate-200 rounded-lg p-4" data-testid="kpi-goals">
      <div className="flex items-start justify-between gap-4">
        <p className="font-medium text-slate-900">{kpi.name}{team && `, ${team}`}</p>
        <button type="button" onClick={onClose} className="text-sm text-brand-primary hover:underline">Close</button>
      </div>
      {hits.length === 0 && <p className="text-sm text-slate-700 mt-2">No goal links to this KPI. Name an owner, or note that it belongs to another group.</p>}
      <ul className="divide-y divide-slate-200 mt-1">
        {hits.slice(0, limit).map(({ goal, person, strength }) => (
          <li key={person.documentId + goal.goalId} className="py-2 text-sm flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
            <span className="text-slate-900 flex-1 min-w-[14rem]">
              <span aria-hidden="true">{LINK_LABELS[strength].symbol} </span>
              <span className="sr-only">{LINK_LABELS[strength].label}: </span>
              {goal.goalText}
            </span>
            <button type="button" onClick={() => onOpenPerson(person.documentId)} className="text-brand-primary hover:underline">
              {personName(person)}
            </button>
          </li>
        ))}
      </ul>
      {hits.length > limit && (
        <button type="button" onClick={() => setLimit(limit + 30)} className="mt-2 text-sm font-medium text-brand-primary hover:underline">
          Show more ({hits.length - limit} left)
        </button>
      )}
    </div>
  );
}
