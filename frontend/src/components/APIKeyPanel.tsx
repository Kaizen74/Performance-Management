import { useState, FormEvent } from 'react';
import { useAnalysis } from '../contexts/AnalysisContext';

type Reader = 'claude' | 'builtin';

const READERS: Array<{ id: Reader; title: string; points: string[] }> = [
  {
    id: 'claude',
    title: 'Claude',
    points: [
      'Reads for meaning, in any language',
      'Needs an Anthropic API key, which is charged per use',
      'Strategy and goal text go to Anthropic. Employee names do not, unless a goal mentions one. Job title and department go only when you ask for suggestions.',
    ],
  },
  {
    id: 'builtin',
    title: 'Built-in checker',
    points: [
      'No key and no cost',
      'Nothing leaves the computer this app runs on',
      'English only. Matches words and common synonyms, so it misses some links.',
    ],
  },
];

export function APIKeyPanel() {
  const { apiKey, setApiKey, setCurrentStep } = useAnalysis();
  const [reader, setReader] = useState<Reader>('claude');
  const [inputKey, setInputKey] = useState(apiKey);
  const [checking, setChecking] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const key = reader === 'claude' ? inputKey.trim() : '';
  const ready = !checking && (reader === 'builtin' || key !== '');

  const handleContinue = async (event: FormEvent) => {
    event.preventDefault();
    if (!ready) return;
    setChecking(true);
    setProblem(null);
    try {
      const response = await fetch('/api/test-connection', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ apiKey: key }),
      });
      const result = response.ok ? await response.json() : null;
      if (result?.connected) {
        setApiKey(key);
        setCurrentStep('uploadStrategy');
        return;
      }
      setProblem(result?.message || 'The app server did not respond. Check that the backend is running.');
    } catch {
      setProblem('The app server did not respond. Check that the backend is running.');
    }
    setChecking(false);
  };

  return (
    <form onSubmit={handleContinue} className="max-w-3xl mx-auto bg-white rounded-lg shadow-sm border border-slate-200 p-6 sm:p-8">
      <h2 className="text-xl font-semibold text-slate-900">Who should read the goals?</h2>
      <p className="text-sm text-slate-600 mt-1 mb-6">
        Either way, the same fixed rules turn what was found into scores.
      </p>

      <fieldset className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <legend className="sr-only">Who should read the goals</legend>
        {READERS.map(({ id, title, points }) => (
          <label
            key={id}
            className={`block rounded-lg border p-5 cursor-pointer transition-colors focus-within:ring-2 focus-within:ring-brand-primary ${
              reader === id ? 'border-brand-primary bg-brand-subtle' : 'border-slate-200 hover:border-slate-400'
            }`}
          >
            <span className="flex items-center gap-3 font-semibold text-slate-900">
              <input
                type="radio"
                name="reader"
                value={id}
                checked={reader === id}
                onChange={() => {
                  setReader(id);
                  setProblem(null);
                }}
                className="w-4 h-4 accent-brand-primary"
              />
              {title}
            </span>
            <ul className="mt-3 space-y-2 text-sm text-slate-600">
              {points.map(point => <li key={point}>{point}</li>)}
            </ul>
          </label>
        ))}
      </fieldset>

      {reader === 'claude' && (
        <div className="mt-6">
          <label htmlFor="apiKey" className="block text-sm font-medium text-slate-700 mb-1">
            Anthropic API key
          </label>
          <input
            id="apiKey"
            type="password"
            autoComplete="off"
            value={inputKey}
            onChange={(e) => setInputKey(e.target.value)}
            placeholder="sk-ant-..."
            className="w-full px-4 py-2 border border-slate-300 rounded-lg focus:ring-2 focus:ring-brand-primary focus:border-brand-primary outline-none"
          />
          <p className="mt-2 text-sm text-slate-600">
            The key is used through this app's server to call Anthropic. It is not saved, so you enter it again
            next time. Create one at console.anthropic.com, under API Keys.
          </p>
        </div>
      )}

      {problem && (
        <p role="alert" className="mt-6 text-sm text-rose-800 bg-rose-50 border border-rose-200 rounded-lg px-4 py-3">
          <span aria-hidden="true">⚠ </span>
          {problem}
        </p>
      )}

      <button
        type="submit"
        disabled={!ready}
        className={`mt-6 w-full px-4 py-3 rounded-lg font-medium transition-colors ${
          ready ? 'bg-brand-primary text-white hover:bg-brand-hover' : 'bg-slate-100 text-slate-500 cursor-not-allowed'
        }`}
      >
        {checking ? 'Checking...' : 'Continue'}
      </button>
    </form>
  );
}
