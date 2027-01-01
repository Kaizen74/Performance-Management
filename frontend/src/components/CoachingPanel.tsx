import { useCallback, useEffect, useState } from 'react';
import { CoachingSet, useAnalysis } from '../contexts/AnalysisContext';
import { api, message } from '../lib/api';
import { OwnWording } from './OwnWording';
import { Button, CARD, Problem } from './ui';

/** Questions that help someone improve their own goals. The app never writes the goal. */
export function CoachingPanel() {
  const { selectedDocumentId, coaching, addCoaching, setCurrentStep, apiKey, model, goalAnalyses } = useAnalysis();
  const [problem, setProblem] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const person = goalAnalyses.find((a) => a.documentId === selectedDocumentId);
  const found = selectedDocumentId ? coaching.get(selectedDocumentId) : undefined;

  const load = useCallback(async () => {
    if (!selectedDocumentId) return;
    setProblem(null);
    try {
      addCoaching(await api<CoachingSet>(`/coaching/${selectedDocumentId}`, {
        method: 'POST', json: { api_key: apiKey, model: model?.id },
      }));
    } catch (error) {
      setProblem(message(error));
    }
  }, [selectedDocumentId, apiKey, model, addCoaching]);

  const needed = !!person && !found;
  useEffect(() => {
    if (needed) load();
  }, [needed, load]);

  return (
    <div className="space-y-6" data-testid="coaching-panel">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">
          Questions{person ? ` for ${person.employeeContext?.employeeName || person.fileName}` : ''}
        </h2>
        <p className="text-slate-600 mt-1 max-w-3xl">
          The person who does the work writes the goal, because people act more on goals they wrote themselves. Talk
          through the questions, write a new version and check it here.
        </p>
      </div>

      {!person && <p className={CARD}>Choose a person on the dashboard first.</p>}
      {problem && (
        <div className="space-y-3">
          <Problem>{problem}</Problem>
          <Button onClick={load}>Try again</Button>
        </div>
      )}
      {needed && !problem && <p role="status" className={`${CARD} text-slate-700`}>Working on the questions...</p>}
      {found?.goals.length === 0 && (
        <p className={CARD}>
          Nothing is missing from the wording of these goals. The manager still needs to judge whether each one is
          achievable and right for the role.
        </p>
      )}

      <ol className="space-y-4">
        {selectedDocumentId && found?.goals.map((goal) => (
          <li key={goal.goalId} className={`${CARD} grid grid-cols-1 lg:grid-cols-2 gap-6`} data-testid="coaching-goal">
            <div>
              <h3 className="text-slate-900 font-medium">{goal.goalText}</h3>
              {goal.strengths.length > 0 && (
                <p className="text-sm text-slate-700 mt-2"><span className="font-medium">Already good:</span> {goal.strengths.join(' ')}</p>
              )}
              <h4 className="text-sm font-medium text-slate-900 mt-4 mb-1">Talk about</h4>
              <ul className="text-slate-800 space-y-2 list-disc pl-5">
                {goal.questions.map((question) => <li key={question}>{question}</li>)}
              </ul>
            </div>
            <OwnWording
              documentId={selectedDocumentId}
              goalId={goal.goalId}
              value={drafts[goal.goalId] ?? goal.goalText}
              onChange={(text) => setDrafts({ ...drafts, [goal.goalId]: text })}
            />
          </li>
        ))}
      </ol>
      {!!found?.goals.length && (
        <p className="text-sm text-slate-600">
          Wording you try here is not saved. To record what was agreed, choose Change in the team review.
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" onClick={() => setCurrentStep('documentDetail')} className="text-slate-600 hover:text-slate-800 transition-colors">
          ← Back to the scorecard
        </button>
        <Button kind="outline" onClick={() => setCurrentStep('teamReview')}>Go to team review</Button>
      </div>
    </div>
  );
}
