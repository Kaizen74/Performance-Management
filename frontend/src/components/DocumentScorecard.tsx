import { useAnalysis, AnalysedGoal, CascadeGoal } from '../contexts/AnalysisContext';
import { STEP_LABELS, trailText } from '../lib/cascade';
import { CRITERIA, LINK_LABELS, QUADRANTS, plural } from '../lib/scoring';
import { ScoringNote } from './ScoringNote';

const PERSPECTIVES = [
  { key: 'financial', label: 'Financial' },
  { key: 'customer', label: 'Customer' },
  { key: 'process', label: 'Internal Process' },
  { key: 'learning', label: 'Learning & Growth' },
];

const CARD = 'bg-white rounded-lg shadow-sm border border-slate-200 p-6';

export function DocumentScorecard() {
  const { selectedDocumentId, goalAnalyses, cascade, setCurrentStep, selectDocument } = useAnalysis();
  const analysis = goalAnalyses.find((a) => a.documentId === selectedDocumentId);

  const backToDashboard = () => {
    selectDocument(null);
    setCurrentStep('dashboard');
  };

  if (!analysis) {
    return (
      <div className={`${CARD} max-w-xl mx-auto text-center`} data-testid="document-scorecard">
        <h2 className="text-xl font-semibold text-slate-900">No one selected</h2>
        <p className="text-slate-600 mt-2 mb-6">Choose an employee on the dashboard to see their goals.</p>
        <button
          type="button"
          onClick={backToDashboard}
          className="px-4 py-2 bg-brand-primary text-white rounded-lg hover:bg-brand-hover transition-colors"
        >
          Go to the dashboard
        </button>
      </div>
    );
  }

  const person = analysis.employeeContext;
  const role = [person?.jobTitle, person?.department].filter(Boolean).join(', ');
  const scores = [
    { label: 'Alignment', value: analysis.overallAlignmentScore, hint: 'How directly the goals serve the strategy' },
    { label: 'Goal quality', value: analysis.overallQualityScore, hint: 'Specific, with a target, a date and a result' },
    { label: 'Coherence', value: analysis.coherenceIndex.score, hint: analysis.coherenceIndex.verdict },
  ];

  return (
    <div className="space-y-6" data-testid="document-scorecard">
      <div className={CARD}>
        <h2 className="text-xl font-semibold text-slate-900">{person?.employeeName || analysis.fileName}</h2>
        <p className="text-sm text-slate-600 mt-1">
          {role && `${role}. `}
          {plural(analysis.goals.length, 'goal')},{' '}
          {analysis.weightBasis === 'weighted' ? 'averaged by goal weight' : 'all counted equally'}.
        </p>
        <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-6">
          {scores.map(({ label, value, hint }) => (
            <div key={label} className="bg-slate-50 rounded-lg p-4">
              <dt className="text-sm text-slate-600">{label}</dt>
              <dd className="text-3xl font-bold text-slate-900 mt-1 tabular-nums">{value}</dd>
              <dd className="text-xs text-slate-600 mt-1">{hint}</dd>
            </div>
          ))}
        </dl>
        {analysis.notes.length > 0 && (
          <ul className="mt-4 space-y-1 text-sm text-slate-700 bg-amber-50 border border-amber-200 rounded-lg px-4 py-3">
            {analysis.notes.map((note) => <li key={note}>{note}</li>)}
          </ul>
        )}
      </div>

      <ScoringNote />

      <div className={CARD}>
        <h3 className="text-lg font-semibold text-slate-900">Goals and the evidence for each</h3>
        <p className="text-sm text-slate-600 mt-1 mb-2">
          Quoted words are copied from the goal and the strategy, so you can check every link yourself.
        </p>
        <ol className="divide-y divide-slate-200">
          {analysis.goals.map((goal) => (
            <GoalRow
              key={goal.goalId}
              goal={goal}
              step={cascade?.goals.find((g) => g.documentId === analysis.documentId && g.goalId === goal.goalId)}
            />
          ))}
        </ol>
        <p className="text-sm text-slate-600 border-t border-slate-200 pt-4">
          Two things the text cannot show are left to the manager: whether each goal is achievable, and whether it is
          right for the role.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900 mb-4">What this set of goals shows</h3>
          <div className="space-y-3 text-sm text-slate-700">
            <p>{analysis.strategicNarrative.alignmentNarrative}</p>
            <p>{analysis.strategicNarrative.rigorNarrative}</p>
            <p>{analysis.strategicNarrative.orphanCheck}</p>
          </div>
          <dl className="grid grid-cols-2 gap-2 mt-5">
            {QUADRANTS.map(({ key, plural: name, meaning, style }) => (
              <div key={key} className={`border rounded p-3 ${style}`}>
                <div className="flex items-baseline justify-between gap-2">
                  <dt className="text-sm font-medium">{name}</dt>
                  <dd className="text-lg font-bold tabular-nums">{analysis.coherenceIndex.quadrantDistribution[key]}</dd>
                </div>
                <dd className="text-xs mt-0.5">{meaning}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900 mb-4">Strategic Coverage</h3>
          <dl className="space-y-3 mb-6">
            {PERSPECTIVES.map(({ key, label }) => {
              const { covered, total } = analysis.strategicCoverage[key] ?? { covered: 0, total: 0 };
              return (
                <div key={key} className="flex items-baseline justify-between text-sm">
                  <dt className="text-slate-600">{label}</dt>
                  <dd className="text-slate-900 font-medium tabular-nums">
                    {total > 0 ? `${covered} of ${total}` : 'None in this strategy'}
                  </dd>
                </div>
              );
            })}
          </dl>
          <h3 className="text-lg font-semibold text-slate-900 mb-3">Next steps</h3>
          <ul className="space-y-2 text-sm text-slate-700 list-disc pl-5">
            {analysis.recommendations.map((rec) => <li key={rec}>{rec}</li>)}
          </ul>
          <button
            type="button"
            onClick={() => setCurrentStep('recommendations')}
            className="mt-5 w-full px-4 py-2 bg-brand-primary text-white rounded-lg hover:bg-brand-hover transition-colors"
          >
            Suggest better wording
          </button>
        </div>
      </div>

      <button type="button" onClick={backToDashboard} className="text-slate-600 hover:text-slate-800 transition-colors">
        ← Back to Dashboard
      </button>
    </div>
  );
}

function GoalRow({ goal, step }: { goal: AnalysedGoal; step?: CascadeGoal }) {
  const link = LINK_LABELS[goal.linkStrength];
  return (
    <li className="py-5" data-testid="goal-row">
      <div className="flex items-start justify-between gap-6">
        <p className="font-medium text-slate-900 min-w-0 break-words">
          <span className="font-mono text-xs text-slate-500 mr-2">{goal.goalId}</span>
          {goal.goalText}
          {goal.weight ? <span className="text-sm font-normal text-slate-500"> ({goal.weight}%)</span> : null}
        </p>
        {goal.assessed && (
          <dl className="flex gap-5 shrink-0 text-right">
            <div>
              <dt className="text-xs text-slate-500">Alignment</dt>
              <dd className="text-lg font-bold text-slate-900 tabular-nums">{goal.alignmentScore}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Quality</dt>
              <dd className="text-lg font-bold text-slate-900 tabular-nums">{goal.qualityScore}</dd>
            </div>
          </dl>
        )}
      </div>

      {!goal.assessed ? (
        <p className="mt-2 text-sm text-slate-700">
          <span className="font-medium">Needs a manual look.</span> {goal.alignmentRationale}
        </p>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2 mt-2 text-xs">
            <span className={`px-2 py-0.5 rounded-full border font-medium ${link.style}`}>
              <span aria-hidden="true">{link.symbol} </span>{link.label}
            </span>
            {CRITERIA.map(({ key, label }) => {
              const met = goal.criteria[key]?.met;
              return (
                <span key={key} className={met ? 'text-slate-800' : 'text-slate-500'}>
                  <span aria-hidden="true">{met ? '✓' : '✗'} </span>
                  {label}
                  <span className="sr-only">: {met ? 'yes' : 'no'}</span>
                </span>
              );
            })}
          </div>

          {goal.links.map((l) => (
            <div key={l.itemId} className="mt-3 bg-slate-50 rounded-lg px-4 py-3 text-sm">
              <p className="text-slate-900">
                <span className="font-mono text-xs text-slate-500 mr-2">{l.itemId}</span>
                {l.itemText}
              </p>
              <dl className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1 text-slate-700">
                <div>
                  <dt className="inline text-slate-500">The goal says </dt>
                  <dd className="inline">“{l.goalQuote}”</dd>
                </div>
                <div>
                  <dt className="inline text-slate-500">The strategy says </dt>
                  <dd className="inline">“{l.strategyQuote}”</dd>
                </div>
              </dl>
              {l.reason && <p className="mt-1 text-slate-600">{l.reason}</p>}
            </div>
          ))}

          {step?.parent?.stated && (
            <p className="mt-3 text-sm text-slate-700">
              <span className="font-medium">Line of sight:</span> {trailText(step)}.{' '}
              <span aria-hidden="true">{STEP_LABELS[step.label].symbol} </span>
              {STEP_LABELS[step.label].label}. {step.reason}
            </p>
          )}
          {step?.guardrailAdvice && (
            <p className="mt-2 text-sm text-slate-700">
              <span className="font-medium">Guardrail:</span> {step.guardrailAdvice}
            </p>
          )}

          {goal.gaps.length > 0 && (
            <p className="mt-3 text-sm text-slate-700">
              <span className="font-medium">To fix:</span> {goal.gaps.join(' ')}
            </p>
          )}
        </>
      )}
    </li>
  );
}
