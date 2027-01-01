import { FormEvent, useCallback, useEffect, useState } from 'react';
import { CascadeKpi, StepLabel, useAnalysis } from '../contexts/AnalysisContext';
import { api, apiLink, message } from '../lib/api';
import { KPI_LABELS, STEP_LABELS } from '../lib/cascade';
import { plural } from '../lib/scoring';
import { Confirm } from './AccountsPanel';
import { Button, CARD, Field, Problem } from './ui';

export interface SavedCheck {
  id: string;
  name: string;
  savedAt: string;
  savedBy: string;
  readBy: { method: 'builtin' | 'claude'; model: string | null };
  goals: number;
}

export interface CheckList {
  checks: SavedCheck[];
  /** True when today's goals and decisions are already in the last check */
  saved: boolean;
}

export interface MovedGoal {
  owner: string;
  change: 'same' | 'changed' | 'added' | 'dropped';
  before: string | null;
  after: string | null;
  labelBefore: StepLabel | null;
  labelAfter: StepLabel | null;
  /** Something agreed last time that has not happened */
  followUp: string | null;
}

export interface Movement {
  check: { id: string; name: string; savedAt: string };
  summary: {
    people: number;
    joined: number;
    left: number;
    goalsBefore: number;
    goalsAfter: number;
    reachBefore: number;
    reachAfter: number;
    same: number;
    changed: number;
    added: number;
    dropped: number;
    followUps: number;
  };
  goals: MovedGoal[];
  kpis: Array<{ id: string; text: string; before: CascadeKpi['status'] | null; after: CascadeKpi['status'] }>;
  notes: string[];
}

const day = (iso: string) => new Date(iso).toLocaleDateString();
const PAGE = 20;

/** Every quarter: keep, change or drop each goal, and see what moved. */
export function RecheckPanel() {
  const { setCurrentStep } = useAnalysis();
  const [list, setList] = useState<CheckList | null>(null);
  const [moved, setMoved] = useState<Movement | null>(null);
  const [name, setName] = useState('');
  const [problem, setProblem] = useState<string | null>(null);

  const compare = useCallback(async (id?: string) => {
    setMoved(await api<Movement>(id ? `/movement?check=${id}` : '/movement').catch(() => null));
  }, []);

  useEffect(() => {
    api<CheckList>('/checks').then(setList).catch((error) => setProblem(message(error)));
    compare();
  }, [compare]);

  const act = async (action: () => Promise<CheckList>) => {
    setProblem(null);
    try {
      setList(await action());
      return true;
    } catch (error) {
      setProblem(message(error));
      return false;
    }
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (await act(() => api<CheckList>('/checks', { method: 'POST', json: { name } }))) setName('');
  };

  return (
    <div className="space-y-6" data-testid="recheck">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Quarterly check</h2>
        <p className="text-slate-600 mt-1 max-w-3xl">
          Goals go stale when nobody looks at them. Each quarter, decide with each person whether to keep, change or drop
          each goal, then see what moved.
        </p>
      </div>
      {problem && <Problem>{problem}</Problem>}

      <ol className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <li className={`${CARD} flex flex-col`}>
          <h3 className="font-semibold text-slate-900">1. Decide on each goal</h3>
          <p className="text-sm text-slate-600 mt-1 mb-4 flex-1">Managers record keep, change or drop after talking with each person.</p>
          <Button kind="outline" onClick={() => setCurrentStep('teamReview')}>Open team reviews</Button>
        </li>
        <li className={`${CARD} flex flex-col`}>
          <h3 className="font-semibold text-slate-900">2. Save this check</h3>
          <p className="text-sm text-slate-600 mt-1 mb-4 flex-1">Keeps today's goals and decisions to compare with next time.</p>
          {list?.saved ? (
            <p className="text-sm text-slate-900"><span aria-hidden="true">✓ </span>Saved as {list.checks[list.checks.length - 1].name}</p>
          ) : (
            <form onSubmit={save} className="space-y-3">
              <Field label="Name" placeholder="For example, March 2027" required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
              <Button type="submit" className="w-full">Save check</Button>
            </form>
          )}
        </li>
        <li className={`${CARD} flex flex-col`}>
          <h3 className="font-semibold text-slate-900">3. Update and check again</h3>
          <p className="text-sm text-slate-600 mt-1 mb-4 flex-1">
            Download the goals with every decision carried out, update them, and upload the file next quarter.
          </p>
          <div className="space-y-3">
            <a
              href={apiLink('/goals/next')} download
              className="block text-center px-4 py-2.5 rounded-lg border border-brand-primary text-sm font-medium text-brand-primary bg-white hover:bg-brand-subtle transition-colors"
            >
              Download the next goals file
            </a>
            <Button kind="secondary" className="w-full" onClick={() => setCurrentStep('uploadGoals')}>Upload updated goals</Button>
          </div>
        </li>
      </ol>

      {moved ? <Moved moved={moved} /> : (
        <p className={CARD}>Nothing to compare yet. Movement appears here once you upload a new goals file after saving a check.</p>
      )}

      {!!list?.checks.length && (
        <section className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900">Saved checks</h3>
          <ul className="divide-y divide-slate-200 mt-2">
            {[...list.checks].reverse().map((check) => (
              <li key={check.id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-sm">
                <span>
                  <span className="block font-medium text-slate-900">{check.name}</span>
                  <span className="text-slate-600">{day(check.savedAt)}, {check.savedBy}. {plural(check.goals, 'goal')}</span>
                </span>
                <span className="flex flex-wrap items-center gap-2">
                  {check.id === moved?.check.id ? <span className="text-slate-600">Shown above</span> : (
                    <Button kind="secondary" onClick={() => compare(check.id)}>Compare with this</Button>
                  )}
                  <Confirm
                    label="Delete check" question={`Delete ${check.name}?`}
                    onConfirm={async () => {
                      if (await act(() => api<CheckList>(`/checks/${check.id}`, { method: 'DELETE' }))) compare();
                    }}
                  />
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <button type="button" onClick={() => setCurrentStep('dashboard')} className="text-slate-600 hover:text-slate-800 transition-colors">
        ← Back to Dashboard
      </button>
    </div>
  );
}

const CHANGES: Array<{ id: MovedGoal['change'] | 'followUp'; label: string }> = [
  { id: 'followUp', label: 'To follow up' },
  { id: 'changed', label: 'Changed' },
  { id: 'added', label: 'Added' },
  { id: 'dropped', label: 'Gone' },
  { id: 'same', label: 'Same' },
];

function Moved({ moved }: { moved: Movement }) {
  const { summary } = moved;
  const inGroup = (id: string) => moved.goals.filter((g) => (id === 'followUp' ? g.followUp : g.change === id));
  const groups = CHANGES.filter(({ id }) => inGroup(id).length > 0);
  const [chosen, setChosen] = useState<string | null>(null);
  const [limit, setLimit] = useState(PAGE);
  const group = groups.find((g) => g.id === chosen) ?? groups[0];
  const shown = group ? inGroup(group.id) : [];
  const kpis = moved.kpis.filter((k) => k.before && k.before !== k.after);
  const tiles = [
    { label: 'Goals that reach the strategy', value: `${summary.reachBefore} of ${summary.goalsBefore}, now ${summary.reachAfter} of ${summary.goalsAfter}` },
    { label: 'Goals that changed', value: `${summary.changed} changed, ${summary.added} added, ${summary.dropped} gone` },
    { label: 'Agreed but not done', value: summary.followUps ? plural(summary.followUps, 'goal') : 'None' },
  ];

  return (
    <section className={CARD} data-testid="movement">
      <h3 className="text-lg font-semibold text-slate-900">What moved since {moved.check.name}</h3>
      <p className="text-sm text-slate-600 mt-1">
        Saved on {day(moved.check.savedAt)}. Counts the {plural(summary.people, 'person', 'people')} in both checks.
        {summary.joined > 0 && ` ${summary.joined} joined since then.`}
        {summary.left > 0 && ` ${summary.left} left.`}
      </p>
      {moved.notes.map((note) => (
        <p key={note} className="mt-3 bg-amber-50 border border-amber-300 rounded-lg px-4 py-3 text-sm text-slate-800">
          <span aria-hidden="true">⚠ </span>{note}
        </p>
      ))}
      <dl className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-5">
        {tiles.map(({ label, value }) => (
          <div key={label} className="bg-slate-50 rounded-lg p-4">
            <dt className="text-sm text-slate-600">{label}</dt>
            <dd className="text-lg font-semibold text-slate-900 mt-1 tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>

      {kpis.length > 0 && (
        <>
          <h4 className="font-semibold text-slate-900 mt-6">KPIs whose ownership moved</h4>
          <ul className="divide-y divide-slate-200 text-sm">
            {kpis.map((k) => (
              <li key={k.id} className="py-2 text-slate-800">
                <span className="font-mono text-xs text-slate-500 mr-2">{k.id}</span>{k.text}:{' '}
                {KPI_LABELS[k.before!].label}, now {KPI_LABELS[k.after].label.toLowerCase()}
              </li>
            ))}
          </ul>
        </>
      )}

      {group && (
        <>
          <div role="group" aria-label="Show goals by what happened to them" className="flex flex-wrap gap-2 mt-6">
            {groups.map(({ id, label }) => (
              <button
                key={id} type="button" aria-pressed={id === group.id}
                onClick={() => { setChosen(id); setLimit(PAGE); }}
                className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
                  id === group.id ? 'bg-brand-primary text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'}`}
              >
                {label} <span className="tabular-nums">{inGroup(id).length}</span>
              </button>
            ))}
          </div>
          <ul className="divide-y divide-slate-200 mt-2">
            {shown.slice(0, limit).map((goal, i) => (
              <li key={`${goal.owner}${i}`} className="py-4 text-sm">
                <p className="text-slate-900 font-medium">{goal.after ?? goal.before}</p>
                <p className="text-slate-600 mt-0.5">
                  {goal.owner}
                  {goal.labelBefore && goal.labelAfter && goal.labelBefore !== goal.labelAfter &&
                    `. ${STEP_LABELS[goal.labelBefore].label}, now ${STEP_LABELS[goal.labelAfter].label.toLowerCase()}`}
                </p>
                {goal.change === 'changed' && <p className="text-slate-700 mt-1">Was: {goal.before}</p>}
                {goal.followUp && <p className="text-slate-900 mt-1">{goal.followUp}</p>}
              </li>
            ))}
          </ul>
          {shown.length > limit && (
            <button type="button" onClick={() => setLimit(limit + 50)} className="text-sm font-medium text-brand-primary hover:underline">
              Show more ({shown.length - limit} left)
            </button>
          )}
        </>
      )}
    </section>
  );
}
