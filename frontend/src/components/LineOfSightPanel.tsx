import { useMemo, useState } from 'react';
import { apiLink } from '../lib/api';
import { useAnalysis, Cascade, CascadeGoal, CascadeKpi, StepLabel } from '../contexts/AnalysisContext';
import { KPI_LABELS, ROLE_LABELS, STEP_LABELS, trailText } from '../lib/cascade';
import { plural } from '../lib/scoring';

const CARD = 'bg-white rounded-lg shadow-sm border border-slate-200 p-6';
const PAGE = 20;

export function LineOfSightPanel() {
  const { cascade, setCurrentStep } = useAnalysis();

  return (
    <div className="space-y-6" data-testid="line-of-sight">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Line of sight</h2>
        <p className="text-slate-600 mt-1 max-w-3xl">
          Follow each goal up to the strategy, see who owns each KPI, and check that shared work is agreed by both
          sides. Nothing here changes a score.
        </p>
      </div>

      {cascade ? (
        <Results cascade={cascade} />
      ) : (
        <p className={CARD}>Run an analysis first. This page is built from those goals.</p>
      )}

      <button
        type="button"
        onClick={() => setCurrentStep('dashboard')}
        className="text-slate-600 hover:text-slate-800 transition-colors"
      >
        ← Back to Dashboard
      </button>
    </div>
  );
}

function Results({ cascade }: { cascade: Cascade }) {
  const { summary, recorded } = cascade;
  // Goals by what they support: a KPI's ID or another goal's key
  const below = useMemo(() => {
    const map = new Map<string, CascadeGoal[]>();
    for (const goal of cascade.goals) {
      if (!goal.parent) continue;
      const above = goal.parent.key ?? `kpi:${goal.parent.id}`;
      map.set(above, [...(map.get(above) ?? []), goal]);
    }
    return map;
  }, [cascade]);
  const pairs = summary.confirmedPartnerships + summary.unconfirmedPartnerships;
  const tiles = [
    { label: 'Goals that reach the strategy', value: `${summary.reachStrategy} of ${summary.goals}`, hint: 'Every step up is shown in the words' },
    {
      label: 'KPIs with one owner',
      value: recorded.roles ? `${summary.kpisWithOneOwner} of ${summary.kpis}` : 'Not recorded',
      hint: recorded.roles ? 'Someone answers for the result' : 'Needs the "Own, Contribute or Monitor" column',
    },
    {
      label: 'Shared work confirmed',
      value: recorded.partners ? `${summary.confirmedPartnerships} of ${pairs}` : 'Not recorded',
      hint: recorded.partners ? 'Both people named each other' : 'Needs the "Works with" column',
    },
    { label: 'Guardrails to agree', value: String(summary.guardrailsMissing), hint: 'Targets that could do harm elsewhere' },
  ];

  return (
    <>
      {cascade.problem && (
        <p role="alert" className="bg-amber-50 border border-amber-300 rounded-lg px-4 py-3 text-sm text-slate-800">
          <span aria-hidden="true">⚠ </span>
          {cascade.problem}
        </p>
      )}

      <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {tiles.map(({ label, value, hint }) => (
          <div key={label} className={CARD}>
            <dt className="text-sm text-slate-600">{label}</dt>
            <dd className="text-2xl font-bold text-slate-900 mt-1 tabular-nums">{value}</dd>
            <dd className="text-xs text-slate-600 mt-1">{hint}</dd>
          </div>
        ))}
      </dl>

      <CompleteFile recorded={recorded} />

      <section className={CARD}>
        <h3 className="text-lg font-semibold text-slate-900">From strategy to people</h3>
        <p className="text-sm text-slate-600 mt-1 mb-4">Open a KPI to see the goals beneath it.</p>
        <div className="divide-y divide-slate-200 border-y border-slate-200">
          {cascade.kpis.map((kpi) => (
            <KpiBranch key={kpi.id} kpi={kpi} below={below} />
          ))}
        </div>
      </section>

      <ToDiscuss goals={cascade.goals} labels={summary.labels} />

      {cascade.partnerships.length > 0 && (
        <section className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900">Shared work</h3>
          <p className="text-sm text-slate-600 mt-1 mb-4">A shared goal counts only when both people list each other.</p>
          <ShortList
            items={cascade.partnerships}
            render={(p) => (
              <li key={`${p.from}|${p.to}`} className="py-2 text-sm text-slate-800">
                <span aria-hidden="true">{p.status === 'confirmed' ? '● ' : '○ '}</span>
                <span className="font-medium">{p.from} and {p.to}.</span>{' '}
                {p.status === 'confirmed' ? 'Confirmed by both.' : `Not confirmed: ${p.to} has not listed ${p.from}.`}
              </li>
            )}
          />
        </section>
      )}

      {cascade.issues.length > 0 && (
        <section className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900">To correct in the goals file</h3>
          <ShortList
            items={cascade.issues}
            render={(issue, i) => (
              <li key={`${issue.goal}|${i}`} className="py-2 text-sm text-slate-800">
                <span className="font-medium">{issue.owner}:</span> {issue.text}
              </li>
            )}
          />
        </section>
      )}
    </>
  );
}

/** Hands back the goals with IDs and likely links filled in, so nobody types them from scratch. */
function CompleteFile({ recorded }: { recorded: Cascade['recorded'] }) {
  const { setCurrentStep } = useAnalysis();
  const started = recorded.parents || recorded.roles || recorded.partners;
  return (
    <section className="bg-slate-50 border border-slate-200 rounded-lg p-6">
      <h3 className="font-semibold text-slate-900">
        {started ? 'Update the connections' : 'Record how the goals connect'}
      </h3>
      <p className="text-sm text-slate-600 mt-1 max-w-3xl">
        {started
          ? 'Download these goals, change the green columns, then upload the file again.'
          : 'So far this page uses only the KPI links found in the wording. Download these goals with IDs and likely KPIs filled in, complete the green columns from the top down, then upload the file.'}
      </p>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 mt-4">
        <a
          href={apiLink('/cascade/workbook')}
          download
          className="inline-flex px-4 py-2 rounded-lg border border-brand-primary text-sm font-medium text-brand-primary bg-white hover:bg-brand-subtle transition-colors"
        >
          Download the goals to complete
        </a>
        <button
          type="button"
          onClick={() => setCurrentStep('uploadGoals')}
          className="text-sm font-medium text-brand-primary hover:underline"
        >
          Upload the completed file
        </button>
      </div>
    </section>
  );
}

function KpiBranch({ kpi, below }: { kpi: CascadeKpi; below: Map<string, CascadeGoal[]> }) {
  const status = KPI_LABELS[kpi.status];
  const top = below.get(`kpi:${kpi.id}`) ?? [];
  const people = [
    ['Owner', kpi.owners],
    ['Contributors', kpi.contributors],
    ['Monitors', kpi.monitors],
    ['Role not stated', kpi.roleNotStated],
  ] as const;

  return (
    <details className="group py-3" data-testid="kpi-branch">
      <summary className="cursor-pointer list-none flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <span aria-hidden="true" className="text-slate-500 group-open:rotate-90 transition-transform">▸</span>
        <span className="font-mono text-xs text-slate-500">{kpi.id}</span>
        <span className="font-medium text-slate-900 flex-1 min-w-[12rem]">{kpi.text}</span>
        <span className="text-sm text-slate-700">
          <span aria-hidden="true">{status.symbol} </span>
          {status.label}
        </span>
        <span className="text-sm text-slate-600 tabular-nums w-16 text-right">{plural(kpi.goals.length, 'goal')}</span>
      </summary>
      <div className="pl-7 pt-3 text-sm">
        {people.filter(([, names]) => names.length > 0).map(([label, names]) => (
          <p key={label} className="text-slate-700">
            <span className="text-slate-500">{label}:</span> {names.slice(0, 8).join(', ')}
            {names.length > 8 && ` and ${names.length - 8} more`}
          </p>
        ))}
        {top.length > 0 ? (
          <Tree nodes={top} below={below} seen={[]} />
        ) : (
          <p className="text-slate-600">No goal supports this. Name an owner, or note that it sits outside this group.</p>
        )}
      </div>
    </details>
  );
}

function Tree({ nodes, below, seen }: { nodes: CascadeGoal[]; below: Map<string, CascadeGoal[]>; seen: string[] }) {
  return (
    <ul className="mt-3 space-y-3">
      {nodes.filter((n) => !seen.includes(n.key)).map((node) => {
        const children = below.get(node.key) ?? [];
        return (
          <li key={node.key} className="border-l-2 border-slate-200 pl-4">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <StepBadge label={node.label} />
              <span className="text-slate-900">{node.text}</span>
            </div>
            <p className="text-slate-600 mt-0.5">
              {node.owner}
              {node.role && `. ${ROLE_LABELS[node.role]}`}
              {node.parent && !node.parent.stated && '. Link found in the wording'}
            </p>
            {children.length > 0 && <Tree nodes={children} below={below} seen={[...seen, node.key]} />}
          </li>
        );
      })}
    </ul>
  );
}

function StepBadge({ label }: { label: StepLabel }) {
  const step = STEP_LABELS[label];
  return (
    <span className={`px-2 py-0.5 rounded-full border text-xs font-medium whitespace-nowrap ${step.style}`}>
      <span aria-hidden="true">{step.symbol} </span>
      {step.label}
    </span>
  );
}

type Filter = Exclude<StepLabel, 'translated'> | 'guardrail';

function ToDiscuss({ goals, labels }: { goals: CascadeGoal[]; labels: Record<StepLabel, number> }) {
  const counts: Record<Filter, number> = {
    copied: labels.copied,
    drifted: labels.drifted,
    unlinked: labels.unlinked,
    not_checked: labels.not_checked,
    guardrail: goals.filter((g) => g.guardrailAdvice).length,
  };
  const filters = (Object.keys(counts) as Filter[]).filter((f) => counts[f] > 0);
  const [chosen, setChosen] = useState<Filter | null>(null);
  const filter = chosen ?? filters[0];
  if (!filter) return null;
  const shown = goals.filter((g) => (filter === 'guardrail' ? g.guardrailAdvice : g.label === filter));

  return (
    <section className={CARD} data-testid="to-discuss">
      <h3 className="text-lg font-semibold text-slate-900">Goals to talk about</h3>
      <div role="group" aria-label="Show goals by what needs settling" className="flex flex-wrap gap-2 mt-3">
        {filters.map((f) => (
          <button
            key={f}
            type="button"
            aria-pressed={f === filter}
            onClick={() => setChosen(f)}
            className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors ${
              f === filter ? 'bg-brand-primary text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            {f === 'guardrail' ? 'Needs a guardrail' : STEP_LABELS[f].label} <span className="tabular-nums">{counts[f]}</span>
          </button>
        ))}
      </div>
      <p className="text-sm text-slate-600 mt-3">
        {filter === 'guardrail' ? 'Agree a second measure that must hold while the target is chased' : STEP_LABELS[filter].meaning}.
      </p>
      <ShortList
        key={filter}
        items={shown}
        render={(goal) => (
          <li key={goal.key} className="py-4 text-sm">
            <p className="text-slate-900 font-medium">{goal.text}</p>
            <p className="text-slate-600 mt-0.5">
              {goal.owner}. {trailText(goal)}
            </p>
            <p className="text-slate-800 mt-1">{filter === 'guardrail' ? goal.guardrailAdvice : goal.reason}</p>
            {filter !== 'guardrail' && goal.parent && (
              <p className="text-slate-800 mt-1">
                Ask {goal.owner} to finish this: “If I achieve this, {goal.parent.type === 'goal' ? 'goal ' : ''}{goal.parent.id} moves because…”
              </p>
            )}
            {goal.suggestion && (
              <p className="text-slate-800 mt-1">
                Could it support goal {goal.suggestion.id}, “{goal.suggestion.text}” ({goal.suggestion.owner})?
              </p>
            )}
          </li>
        )}
      />
    </section>
  );
}

function ShortList<T>({ items, render }: { items: T[]; render: (item: T, index: number) => JSX.Element }) {
  const [limit, setLimit] = useState(PAGE);
  return (
    <>
      <ul className="divide-y divide-slate-200">{items.slice(0, limit).map(render)}</ul>
      {items.length > limit && (
        <button
          type="button"
          onClick={() => setLimit(limit + 50)}
          className="mt-3 text-sm font-medium text-brand-primary hover:underline"
        >
          Show more ({items.length - limit} left)
        </button>
      )}
    </>
  );
}
