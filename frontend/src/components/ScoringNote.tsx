import { useAnalysis } from '../contexts/AnalysisContext';

const BENCHMARK_LABELS = {
  none: '○ Not yet checked against HR raters',
  too_few: '○ HR check not finished: too few goals rated',
  raters_disagree: '◐ HR check not finished: the raters disagree with each other',
  not_ready: '▼ HR check: do not rely on these scores yet',
  ready: '● HR check passed',
};

/** Who read the goals, whether people have checked it, and what the scores are for. */
export function ScoringNote() {
  const { goalAnalyses, benchmark, model, setCurrentStep } = useAnalysis();
  const scoring = goalAnalyses[0]?.scoring;
  if (!scoring) return null;

  return (
    <section
      aria-label="How these goals were scored"
      className="bg-white rounded-lg border border-slate-200 px-5 py-4 text-sm text-slate-600"
      data-testid="scoring-note"
    >
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 mb-2">
        <span className="font-semibold text-slate-900">
          {scoring.method === 'claude' ? `Read by ${model?.name ?? 'Claude'}` : 'Read by the built-in checker'}
        </span>
        <span>{BENCHMARK_LABELS[benchmark?.status ?? 'none']}</span>
        <button
          type="button"
          onClick={() => setCurrentStep('benchmark')}
          className="font-medium text-brand-primary hover:underline"
        >
          {benchmark ? 'See the check' : 'Check it with two HR raters'}
        </button>
      </div>
      <p className="max-w-3xl">
        {scoring.method === 'builtin' &&
          'The built-in checker matches words and common synonyms, so it can miss links that are worded very differently. '}
        Scores describe how goals are written, not how people perform. Use them to start a conversation, not for
        ratings, pay or promotion.
      </p>
    </section>
  );
}
