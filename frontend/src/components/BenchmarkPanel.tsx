import { useState, FormEvent } from 'react';
import { useAnalysis, Agreement, BenchmarkResult } from '../contexts/AnalysisContext';
import { LINK_LABELS } from '../lib/scoring';

const CARD = 'bg-white rounded-lg shadow-sm border border-slate-200 p-6';

const STATUS: Record<BenchmarkResult['status'], { title: string; symbol: string; style: string }> = {
  ready: { title: 'The app agrees with your raters', symbol: '●', style: 'bg-teal-50 border-teal-200' },
  not_ready: { title: 'Do not rely on the scores yet', symbol: '▼', style: 'bg-rose-50 border-rose-200' },
  raters_disagree: { title: 'The raters disagree with each other', symbol: '◐', style: 'bg-amber-50 border-amber-200' },
  too_few: { title: 'Not enough goals rated', symbol: '○', style: 'bg-slate-100 border-slate-300' },
};

export function BenchmarkPanel() {
  const { benchmark, setBenchmark, goalAnalyses, setCurrentStep } = useAnalysis();
  const [files, setFiles] = useState<{ a: File | null; b: File | null }>({ a: null, b: null });
  const [working, setWorking] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const downloadSheet = async () => {
    setProblem(null);
    try {
      const response = await fetch('/api/benchmark/sheet');
      if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = 'goal_rating_sheet.xlsx';
      link.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setProblem((e instanceof Error && e.message) || 'The rating sheet could not be downloaded.');
    }
  };

  const compare = async (event: FormEvent) => {
    event.preventDefault();
    if (!files.a || !files.b) return;
    setWorking(true);
    setProblem(null);
    const form = new FormData();
    form.append('rater_a', files.a);
    form.append('rater_b', files.b);
    try {
      const response = await fetch('/api/benchmark/compare', { method: 'POST', body: form });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail);
      setBenchmark(data);
    } catch (e) {
      setProblem((e instanceof Error && e.message) || 'The sheets could not be compared.');
    } finally {
      setWorking(false);
    }
  };

  return (
    <div className="space-y-6" data-testid="benchmark-panel">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Check the scores against people</h2>
        <p className="text-slate-600 mt-1 max-w-3xl">
          Two HR partners rate the same goals without seeing the app's answers or each other's. If the app agrees with
          them about as well as they agree with each other, you can rely on it for this strategy.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900">1. Send the sheet to two raters</h3>
          <p className="text-sm text-slate-600 mt-2">
            It holds up to 150 goals from this analysis, without names or scores, plus a short guide. Raters need at
            least 50 goals in common. Check first that no goal mentions someone by name.
          </p>
          <button
            type="button"
            onClick={downloadSheet}
            disabled={goalAnalyses.length === 0}
            className="mt-5 px-4 py-2 border border-brand-primary text-brand-primary rounded-lg hover:bg-brand-subtle transition-colors disabled:border-slate-300 disabled:text-slate-500 disabled:cursor-not-allowed"
          >
            Download the rating sheet
          </button>
          {goalAnalyses.length === 0 && (
            <p className="mt-3 text-sm text-slate-600">Run an analysis first. The sheet is made from those goals.</p>
          )}
        </div>

        <form onSubmit={compare} className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900">2. Upload both finished sheets</h3>
          <div className="mt-3 space-y-3">
            {(['a', 'b'] as const).map((rater) => (
              <label key={rater} className="block text-sm text-slate-700">
                {rater === 'a' ? 'First rater' : 'Second rater'}
                <input
                  type="file"
                  accept=".xlsx"
                  data-testid={`rater-${rater}`}
                  onChange={(e) => {
                    const file = e.target.files?.[0] ?? null;
                    setFiles((prev) => ({ ...prev, [rater]: file }));
                  }}
                  className="block w-full mt-1 text-sm text-slate-600 file:mr-3 file:px-3 file:py-1.5 file:rounded file:border-0 file:bg-slate-100 file:text-slate-700 hover:file:bg-slate-200"
                />
              </label>
            ))}
          </div>
          <button
            type="submit"
            disabled={!files.a || !files.b || working}
            className="mt-5 px-4 py-2 bg-brand-primary text-white rounded-lg hover:bg-brand-hover transition-colors disabled:bg-slate-100 disabled:text-slate-500 disabled:cursor-not-allowed"
          >
            {working ? 'Comparing...' : 'Compare'}
          </button>
        </form>
      </div>

      {problem && (
        <p role="alert" className="text-sm text-rose-800 bg-rose-50 border border-rose-200 rounded-lg px-4 py-3">
          <span aria-hidden="true">⚠ </span>{problem}
        </p>
      )}

      {benchmark && <Result result={benchmark} />}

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

function Result({ result }: { result: BenchmarkResult }) {
  const status = STATUS[result.status];
  const rows: Array<[string, Agreement]> = [
    ['Is the goal linked to the strategy?', result.links],
    ['Does it state a result?', result.results],
  ];
  const score = (value: number | null) => (value === null ? 'n/a' : value.toFixed(2));

  return (
    <section aria-label="Result" className="space-y-6" data-testid="benchmark-result">
      <div className={`rounded-lg border p-6 ${status.style}`}>
        <h3 className="text-lg font-semibold text-slate-900">
          <span aria-hidden="true">{status.symbol} </span>{status.title}
        </h3>
        <p className="text-slate-700 mt-1 max-w-3xl">{result.message}</p>
      </div>

      <div className={CARD}>
        <h3 className="text-lg font-semibold text-slate-900">Agreement on {result.rated} goals</h3>
        <p className="text-sm text-slate-600 mt-1 max-w-3xl">
          1.00 is perfect and 0.00 is no better than guessing. {result.threshold.toFixed(2)} or more is usually called
          substantial. The percentage is how often the answers were identical.
        </p>
        <div className="overflow-x-auto mt-4">
          <table className="w-full text-sm text-left">
            <thead className="text-slate-600 border-b border-slate-200">
              <tr>
                <th scope="col" className="py-2 pr-4 font-medium">Question</th>
                <th scope="col" className="py-2 px-4 font-medium text-right">Rater with rater</th>
                <th scope="col" className="py-2 pl-4 font-medium text-right">App with raters</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 tabular-nums">
              {rows.map(([label, a]) => (
                <tr key={label}>
                  <th scope="row" className="py-3 pr-4 font-normal text-slate-900">{label}</th>
                  <td className="py-3 px-4 text-right">{score(a.betweenRaters)} <span className="text-slate-500">({a.betweenRatersExact}%)</span></td>
                  <td className="py-3 pl-4 text-right">{score(a.appWithRaters)} <span className="text-slate-500">({a.appWithRatersExact}%)</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {result.sameItem.agreedByRaters > 0 && (
          <p className="text-sm text-slate-700 mt-4">
            Both raters named the same KPI or priority for {result.sameItem.agreedByRaters} goals. The app found it too
            for {result.sameItem.appFoundIt} of them.
          </p>
        )}
      </div>

      {result.toReview.length > 0 && (
        <div className={CARD}>
          <h3 className="text-lg font-semibold text-slate-900 mb-3">Goals where both raters disagreed with the app</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-slate-600 border-b border-slate-200">
                <tr>
                  <th scope="col" className="py-2 pr-4 font-medium">Goal</th>
                  <th scope="col" className="py-2 px-4 font-medium">Raters</th>
                  <th scope="col" className="py-2 pl-4 font-medium">App</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 align-top">
                {result.toReview.map((row) => (
                  <tr key={row.ref}>
                    <td className="py-3 pr-4 text-slate-900">{row.goal}</td>
                    <td className="py-3 px-4 whitespace-nowrap">{LINK_LABELS[row.raters].label}</td>
                    <td className="py-3 pl-4 whitespace-nowrap">{LINK_LABELS[row.app].label}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
