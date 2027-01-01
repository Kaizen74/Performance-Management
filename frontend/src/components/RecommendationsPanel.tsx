import { useState, useEffect, useCallback } from 'react';
import { useAnalysis, RecommendationSet } from '../contexts/AnalysisContext';

const CARD = 'bg-white rounded-lg shadow-sm border border-slate-200 p-6';

export function RecommendationsPanel() {
  const {
    selectedDocumentId, recommendations, addRecommendations, setCurrentStep, selectDocument, apiKey, model, goalAnalyses,
  } = useAnalysis();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const person = goalAnalyses.find((a) => a.documentId === selectedDocumentId);
  const suggestions = selectedDocumentId ? recommendations.get(selectedDocumentId) : undefined;

  const fetchSuggestions = useCallback(async () => {
    if (!selectedDocumentId) return;
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`/api/recommendations/${selectedDocumentId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: apiKey, model: model?.id }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Suggestions could not be made.');
      addRecommendations(selectedDocumentId, data as RecommendationSet);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Suggestions could not be made.');
    } finally {
      setLoading(false);
    }
  }, [selectedDocumentId, apiKey, model, addRecommendations]);

  const needed = !!selectedDocumentId && !suggestions;
  useEffect(() => {
    if (needed) fetchSuggestions();
  }, [needed, fetchSuggestions]);

  const backToDashboard = () => {
    selectDocument(null);
    setCurrentStep('dashboard');
  };

  const copyAll = async () => {
    if (!suggestions) return;
    await navigator.clipboard.writeText(suggestions.recommendations.map((r) => r.suggestedWording).join('\n\n'));
    setCopied(true);
    setTimeout(() => setCopied(false), 2500);
  };

  let body;
  if (!person) {
    body = <p className={CARD}>Choose an employee on the dashboard to see suggestions for their goals.</p>;
  } else if (error) {
    body = (
      <div role="alert" className={CARD}>
        <p className="text-slate-900 font-medium">Suggestions could not be made</p>
        <p className="text-slate-700 mt-1 mb-4">{error}</p>
        <button
          type="button"
          onClick={fetchSuggestions}
          className="px-4 py-2 bg-brand-primary text-white rounded-lg hover:bg-brand-hover transition-colors"
        >
          Try again
        </button>
      </div>
    );
  } else if (loading || !suggestions) {
    body = <p role="status" className={`${CARD} text-slate-700`}>Working on suggestions...</p>;
  } else if (suggestions.recommendations.length === 0) {
    body = (
      <p className={CARD}>
        No gaps were found in the wording of these goals. The manager still needs to judge whether each one is
        achievable and right for the role.
      </p>
    );
  } else {
    body = (
      <ol className="space-y-4">
        {suggestions.recommendations.map((rec) => (
          <li key={rec.recommendationId} className={CARD} data-testid="recommendation-card">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div>
                <h3 className="text-sm font-medium text-slate-500 mb-1">
                  Current goal <span className="font-mono text-xs">{rec.goalId}</span>
                </h3>
                <p className="text-slate-900">{rec.originalGoal}</p>
                <h3 className="text-sm font-medium text-slate-500 mt-4 mb-1">What to fix</h3>
                <ul className="text-sm text-slate-700 space-y-1 list-disc pl-5">
                  {rec.gaps.map((gap) => <li key={gap}>{gap}</li>)}
                </ul>
              </div>
              <div>
                <h3 className="text-sm font-medium text-slate-500 mb-1">A starting point</h3>
                <p className="text-slate-900 bg-brand-subtle rounded-lg px-4 py-3">
                  <Blanks text={rec.suggestedWording} />
                </p>
                {rec.rationale && <p className="text-sm text-slate-600 mt-2">{rec.rationale}</p>}
                <h3 className="text-sm font-medium text-slate-500 mt-4 mb-1">Settle together</h3>
                <ul className="text-sm text-slate-700 space-y-1 list-disc pl-5">
                  {rec.questions.map((question) => <li key={question}>{question}</li>)}
                </ul>
              </div>
            </div>
            {rec.links.length > 0 && (
              <p className="text-sm text-slate-600 mt-4 pt-4 border-t border-slate-200">
                Supports{' '}
                {rec.links.map((l, i) => (
                  <span key={l.itemId}>
                    {i > 0 && '; '}
                    <span className="font-mono text-xs">{l.itemId}</span> {l.itemText}
                  </span>
                ))}
              </p>
            )}
          </li>
        ))}
      </ol>
    );
  }

  return (
    <div className="space-y-6" data-testid="recommendations-panel">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">
          Suggested wording{person ? ` for ${person.employeeContext?.employeeName || person.fileName}` : ''}
        </h2>
        <p className="text-slate-600 mt-1 max-w-3xl">
          These start a conversation between manager and employee. The app never fills in a number it cannot find, so
          the blanks are for them to agree.
        </p>
      </div>

      {body}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" onClick={backToDashboard} className="text-slate-600 hover:text-slate-800 transition-colors">
          ← Back to Dashboard
        </button>
        <div className="flex items-center gap-3">
          {!!suggestions?.recommendations.length && (
            <button
              type="button"
              onClick={copyAll}
              className="px-4 py-2 border border-slate-300 rounded-lg text-slate-700 hover:bg-slate-50 transition-colors"
            >
              {copied ? 'Copied' : 'Copy wording'}
            </button>
          )}
          <button
            type="button"
            onClick={() => setCurrentStep('export')}
            className="px-4 py-2 bg-brand-primary text-white rounded-lg hover:bg-brand-hover transition-colors"
          >
            Export Reports
          </button>
        </div>
      </div>
    </div>
  );
}

/** Makes the [blanks] stand out from the rest of the sentence. */
function Blanks({ text }: { text: string }) {
  return (
    <>
      {text.split(/(\[[^\]]+\])/).map((part, i) =>
        part.startsWith('[') ? (
          <span key={i} className="font-medium text-brand-deep underline decoration-dotted underline-offset-4">{part}</span>
        ) : (
          part
        )
      )}
    </>
  );
}
