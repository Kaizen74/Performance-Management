import { useState } from 'react';
import { AnalysedGoal, useAnalysis } from '../contexts/AnalysisContext';
import { api, message } from '../lib/api';
import { LINK_LABELS } from '../lib/scoring';
import { Button, Problem } from './ui';

export interface WordingCheck {
  before: AnalysedGoal;
  after: AnalysedGoal;
  readBy: 'builtin' | 'claude';
}

/** People write their own goal. The app only says what it finds in it. */
export function OwnWording({ documentId, goalId, value, onChange }: {
  documentId: string;
  goalId: string;
  value: string;
  onChange: (text: string) => void;
}) {
  const { apiKey, model } = useAnalysis();
  const [check, setCheck] = useState<(WordingCheck & { text: string }) | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const id = `wording-${documentId}-${goalId}`;

  const run = async () => {
    setBusy(true);
    setProblem(null);
    try {
      const json = { documentId, goalId, text: value, api_key: apiKey, model: model?.id };
      setCheck({ ...(await api<WordingCheck>('/team/wording', { method: 'POST', json })), text: value });
    } catch (error) {
      setProblem(message(error));
    }
    setBusy(false);
  };

  const after = check?.after;
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium text-slate-700 mb-1">In your own words</label>
      <textarea
        id={id}
        rows={3}
        maxLength={1000}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-3 py-2 border border-slate-300 rounded-lg text-slate-900"
      />
      <Button kind="outline" className="mt-2" disabled={busy || value.trim().length < 3} onClick={run}>
        {busy ? 'Checking...' : 'Check my wording'}
      </Button>
      {problem && <div className="mt-3"><Problem>{problem}</Problem></div>}
      {check && after && (
        <div role="status" className="mt-3 text-sm bg-slate-50 border border-slate-200 rounded-lg px-4 py-3" data-testid="wording-check">
          {check.text !== value && <p className="text-slate-600 mb-1">This is about the wording before your last change.</p>}
          {!after.assessed ? (
            <p className="text-slate-800">The app could not read this. Your manager can still judge it.</p>
          ) : (
            <>
              <p className="text-slate-900">
                <span aria-hidden="true">{LINK_LABELS[after.linkStrength].symbol} </span>
                {LINK_LABELS[after.linkStrength].label}
                {after.links[0] && `: ${after.links[0].itemText}`}
              </p>
              {after.gaps.length > 0 ? (
                <ul className="list-disc pl-5 mt-1 text-slate-700">{after.gaps.map((gap) => <li key={gap}>{gap}</li>)}</ul>
              ) : (
                <p className="text-slate-700 mt-1">Nothing is missing from the wording. Only you two can say whether it is realistic.</p>
              )}
            </>
          )}
          <p className="text-slate-600 mt-2">Read by {check.readBy === 'builtin' ? 'the built-in checker' : 'Claude'}.</p>
        </div>
      )}
    </div>
  );
}
