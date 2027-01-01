import { useEffect, useRef, useState } from 'react';
import { RunState, useAnalysis, WorkspaceState } from '../contexts/AnalysisContext';
import { api, message } from '../lib/api';
import { Button, CARD, Problem } from './ui';

const STAGES = [
  { id: 'strategy', label: 'Read the strategy' },
  { id: 'goals', label: "Check everyone's goals against it" },
  { id: 'cascade', label: 'Connect the goals to each other' },
] as const;

const TITLES: Record<RunState['status'], string> = {
  none: 'Starting', waiting: 'Waiting for another analysis to finish', running: 'Reading the goals', done: 'Finished',
  failed: 'The analysis stopped', stopped: 'You stopped the analysis', interrupted: 'The analysis was interrupted',
};

/**
 * Follows an analysis that runs on the server. Closing this page does not stop
 * it, and anyone already read is kept if it does stop.
 */
export function AnalysisProgress() {
  const { apiKey, model, runRequested, requestRun, restore, needReader } = useAnalysis();
  const [run, setRun] = useState<RunState | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const starting = useRef(false);

  const start = async () => {
    setProblem(null);
    try {
      setRun(await api<RunState>('/analyze', { method: 'POST', json: { api_key: apiKey, model: model?.id } }));
    } catch (error) {
      setProblem(message(error));
    }
    requestRun(false);
    starting.current = false;
  };

  useEffect(() => {
    if (!runRequested || starting.current) return;
    starting.current = true;
    start();
  }, [runRequested]);

  const active = run?.status === 'running' || run?.status === 'waiting';
  useEffect(() => {
    if (runRequested || (run && !active)) return;
    let cancelled = false;
    const look = async () => {
      try {
        const now = await api<RunState>('/analyze');
        if (cancelled) return;
        setProblem(null);
        if (now.status === 'done') {
          const state = await api<WorkspaceState>('/workspace');
          if (!cancelled) restore(state, 'framework');
          return;
        }
        setRun(now);
      } catch (error) {
        // Keep looking. The run carries on without this page.
        if (!cancelled) setProblem(message(error));
      }
    };
    look();
    const timer = setInterval(look, 1000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [runRequested, active]);

  const again = () => (needReader() ? undefined : start());
  const stage = STAGES.findIndex((s) => s.id === run?.stage);
  const share = run?.total ? Math.round((100 * run.done) / run.total) : 0;

  return (
    <div className={`${CARD} max-w-xl mx-auto sm:p-8`} data-testid="analysis-progress">
      <h2 className="text-xl font-semibold text-slate-900" role="status">{TITLES[run?.status ?? 'none']}</h2>
      {active && (
        <p className="text-slate-600 mt-1">You can close this page. The analysis carries on, and the results will be here when you come back.</p>
      )}
      {run && !active && run.canContinue && (
        <p className="text-slate-600 mt-1">{run.done} of {run.total} people are done and kept. Continuing reads only the others.</p>
      )}

      <div className="mt-6">
        <div className="flex justify-between text-sm text-slate-700 mb-2">
          <span>People read</span>
          <span className="tabular-nums">{run?.total ? `${run.done} of ${run.total}` : 'Not started'}</span>
        </div>
        <div
          role="progressbar" aria-label="People read" aria-valuemin={0} aria-valuemax={100} aria-valuenow={share}
          className="w-full h-3 bg-slate-100 rounded-full overflow-hidden"
        >
          <div className="h-full bg-brand-primary rounded-full transition-all duration-500" style={{ width: `${share}%` }} />
        </div>
      </div>

      <ol className="mt-6 space-y-3">
        {STAGES.map((s, i) => (
          <li key={s.id} className={`flex items-center gap-3 ${i === stage && active ? 'text-slate-900 font-medium' : 'text-slate-600'}`}>
            <span aria-hidden="true" className="w-5 text-center">{i < stage ? '✓' : i === stage && active ? '●' : '○'}</span>
            {s.label}
            <span className="sr-only">{i < stage ? ', done' : i === stage && active ? ', in progress' : ', to do'}</span>
          </li>
        ))}
      </ol>

      {(problem || run?.error) && <div className="mt-6"><Problem>{problem ?? run?.error}</Problem></div>}

      <div className="flex flex-wrap gap-3 mt-6">
        {active && <Button kind="secondary" onClick={() => api<RunState>('/analyze', { method: 'DELETE' }).catch(() => undefined)}>Stop</Button>}
        {!active && (run || problem) && !runRequested && (
          <>
            <Button onClick={again}>{run?.canContinue ? 'Continue' : 'Try again'}</Button>
            <Button kind="secondary" onClick={() => needReader(true)}>Change who reads the goals</Button>
          </>
        )}
      </div>
    </div>
  );
}
