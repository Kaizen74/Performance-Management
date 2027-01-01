import { useCallback, useEffect, useState } from 'react';
import { StepLabel, useAnalysis } from '../contexts/AnalysisContext';
import { useSession } from '../contexts/SessionContext';
import { api, message } from '../lib/api';
import { STEP_LABELS } from '../lib/cascade';
import { plural } from '../lib/scoring';
import { OwnWording } from './OwnWording';
import { Button, CARD, Problem, Select } from './ui';

export interface TeamSummary {
  /** Empty for people with nobody in the Manager column */
  manager: string;
  people: number;
  goals: number;
  toDiscuss: number;
  decided: number;
}

export interface GoalDecision {
  choice: 'keep' | 'change' | 'drop';
  note: string;
  wording: string;
  by: string;
  at: string;
}

export interface TeamGoal {
  goalId: string;
  code: string;
  text: string;
  weight: number | string | null;
  label: StepLabel;
  reason: string;
  trail: Array<{ type: 'goal' | 'kpi'; id: string; text: string; owner: string | null }>;
  strengths: string[];
  questions: string[];
  guardrailAdvice: string | null;
  toDiscuss: boolean;
  decision: GoalDecision | null;
}

export interface Team {
  manager: string;
  people: Array<{ documentId: string; name: string; jobTitle: string | null; goals: TeamGoal[] }>;
  managerGoals: Array<{ code: string; text: string; kpi: string | null }>;
}

const teamName = (manager: string) => (manager ? `Team of ${manager}` : 'No manager recorded');
export const inTeam = (path: string, manager: string) => `${path}?manager=${encodeURIComponent(manager)}`;

/** Loads the teams this person may open, and remembers which one is on screen. */
export function useTeams() {
  const { teamManager, setTeamManager } = useAnalysis();
  const [teams, setTeams] = useState<TeamSummary[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setTeams((await api<{ teams: TeamSummary[] }>('/teams')).teams);
      setProblem(null);
    } catch (error) {
      setProblem(message(error));
    }
  }, []);
  useEffect(() => {
    reload();
  }, [reload]);

  const current = teams?.find((t) => t.manager === teamManager) ?? teams?.[0] ?? null;
  return { teams, current, problem, reload, choose: setTeamManager };
}

export function TeamPicker({ teams, current, onChoose }: {
  teams: TeamSummary[]; current: TeamSummary; onChoose: (manager: string) => void;
}) {
  if (teams.length < 2) return null;
  return (
    <div className="w-full sm:w-80">
      <Select label="Team" value={current.manager} onChange={(e) => onChoose(e.target.value)}>
        {teams.map((t) => <option key={t.manager} value={t.manager}>{teamName(t.manager)} ({plural(t.people, 'person', 'people')})</option>)}
      </Select>
    </div>
  );
}

/** A short page for a manager: what to ask about each goal, and what was agreed. No scores. */
export function TeamReviewPanel() {
  const { setCurrentStep } = useAnalysis();
  const { workspace } = useSession();
  const { teams, current, problem, reload, choose } = useTeams();
  const [team, setTeam] = useState<Team | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [everything, setEverything] = useState(false);

  const manager = current?.manager;
  useEffect(() => {
    if (manager === undefined) return;
    let cancelled = false;
    setTeam(null);
    api<Team>(inTeam('/team', manager))
      .then((found) => !cancelled && setTeam(found))
      .catch((error) => !cancelled && setFailed(message(error)));
    return () => {
      cancelled = true;
    };
  }, [manager]);

  const decided = (documentId: string, goalId: string, decision: GoalDecision | null) => {
    setTeam((now) => now && {
      ...now,
      people: now.people.map((p) => p.documentId !== documentId ? p : {
        ...p, goals: p.goals.map((g) => (g.goalId === goalId ? { ...g, decision } : g)),
      }),
    });
    reload();
  };

  const wanted = (goal: TeamGoal) => everything || goal.toDiscuss || goal.decision;
  const people = team?.people.filter((p) => p.goals.some(wanted)) ?? [];

  return (
    <div className="space-y-6" data-testid="team-review">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">{current ? teamName(current.manager) : 'Team review'}</h2>
          <p className="text-slate-600 mt-1 max-w-3xl">
            Ask the questions, listen, and record what you both agreed: keep the goal, change it or drop it.
          </p>
        </div>
        {teams && current && <TeamPicker teams={teams} current={current} onChoose={choose} />}
      </div>

      {(problem || failed) && <Problem>{problem ?? failed}</Problem>}
      {teams?.length === 0 && (
        <p className={CARD}>
          {workspace?.role === 'manager'
            ? `Nobody in the goals file names ${workspace.manager} as their manager. Ask your administrator to check the name.`
            : 'There are no goals to review yet.'}
        </p>
      )}

      {team && current && (
        <>
          <div className={`${CARD} flex flex-wrap items-center justify-between gap-4`}>
            <p className="text-slate-800">
              <span className="font-semibold tabular-nums">{current.decided} of {current.goals}</span> goals have a decision.{' '}
              <span className="tabular-nums">{current.toDiscuss}</span> {current.toDiscuss === 1 ? 'has' : 'have'} something to talk about.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button kind="secondary" aria-pressed={everything} onClick={() => setEverything(!everything)}>
                {everything ? 'Show only goals to talk about' : 'Show every goal'}
              </Button>
              {current.manager && <Button kind="outline" onClick={() => setCurrentStep('teamCard')}>Make a team card</Button>}
            </div>
          </div>

          {team.managerGoals.length > 0 && (
            <details className="bg-slate-50 border border-slate-200 rounded-lg px-6 py-4">
              <summary className="cursor-pointer font-medium text-slate-900">The goals this team supports</summary>
              <ul className="list-disc pl-5 mt-2 space-y-1 text-sm text-slate-800">
                {team.managerGoals.map((g) => <li key={g.code + g.text}>{g.code && `${g.code}: `}{g.text}</li>)}
              </ul>
            </details>
          )}

          {people.length === 0 && <p className={CARD}>Nothing is missing from the wording of these goals. Choose "Show every goal" to record decisions.</p>}
          {people.map((person) => (
            <section key={person.documentId} className={CARD} data-testid="review-person">
              <h3 className="text-lg font-semibold text-slate-900">{person.name}</h3>
              {person.jobTitle && <p className="text-sm text-slate-600">{person.jobTitle}</p>}
              <ul className="divide-y divide-slate-200 mt-2">
                {person.goals.filter(wanted).map((goal) => (
                  <ReviewGoal
                    key={goal.goalId}
                    documentId={person.documentId}
                    goal={goal}
                    onDecided={(d) => decided(person.documentId, goal.goalId, d)}
                  />
                ))}
              </ul>
            </section>
          ))}
        </>
      )}

      {workspace?.role === 'editor' && (
        <button type="button" onClick={() => setCurrentStep('dashboard')} className="text-slate-600 hover:text-slate-800 transition-colors">
          ← Back to Dashboard
        </button>
      )}
    </div>
  );
}

const CHOICES = [
  { id: 'keep', label: 'Keep' },
  { id: 'change', label: 'Change' },
  { id: 'drop', label: 'Drop' },
] as const;

function ReviewGoal({ documentId, goal, onDecided }: {
  documentId: string; goal: TeamGoal; onDecided: (decision: GoalDecision | null) => void;
}) {
  const saved = goal.decision;
  const [note, setNote] = useState(saved?.note ?? '');
  const [wording, setWording] = useState(saved?.wording || goal.text);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const step = STEP_LABELS[goal.label];
  const newWording = wording.trim() === goal.text.trim() ? '' : wording.trim();
  const unsaved = !!saved && (note.trim() !== saved.note || (saved.choice === 'change' && newWording !== saved.wording));

  const save = async (choice: GoalDecision['choice'] | null) => {
    setBusy(true);
    setProblem(null);
    try {
      const json = { documentId, goalId: goal.goalId, choice, note, wording: choice === 'change' ? newWording : '' };
      onDecided((await api<{ decision: GoalDecision | null }>('/team/decision', { method: 'PUT', json })).decision);
    } catch (error) {
      setProblem(message(error));
    }
    setBusy(false);
  };

  return (
    <li className="py-5" data-testid="review-goal">
      <p className="text-slate-900 font-medium">{goal.text}</p>
      <p className="text-sm text-slate-700 mt-1">
        <span aria-hidden="true">{step.symbol} </span>
        <span className="font-medium">{step.label}.</span> {goal.reason}
      </p>
      {goal.questions.length > 0 && (
        <ul className="list-disc pl-5 mt-3 space-y-1 text-slate-800">{goal.questions.map((q) => <li key={q}>{q}</li>)}</ul>
      )}
      {goal.guardrailAdvice && <p className="text-sm text-slate-700 mt-3"><span className="font-medium">Guardrail:</span> {goal.guardrailAdvice}</p>}

      <div role="group" aria-label={`Decision for: ${goal.text}`} className="flex flex-wrap items-center gap-2 mt-4">
        {CHOICES.map(({ id, label }) => (
          <Button
            key={id}
            kind={saved?.choice === id ? 'primary' : 'secondary'}
            aria-pressed={saved?.choice === id}
            disabled={busy}
            onClick={() => save(saved?.choice === id ? null : id)}
          >
            {saved?.choice === id && <span aria-hidden="true">✓ </span>}
            {label}
          </Button>
        ))}
        {saved && <span className="text-sm text-slate-600">Saved by {saved.by}, {new Date(saved.at).toLocaleDateString()}</span>}
      </div>

      {saved && (
        <div className="mt-4 space-y-4 max-w-2xl">
          {saved.choice === 'change' && (
            <OwnWording documentId={documentId} goalId={goal.goalId} value={wording} onChange={setWording} />
          )}
          <label className="block text-sm">
            <span className="block font-medium text-slate-700 mb-1">What did you agree? (optional)</span>
            <textarea
              rows={2} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-slate-900"
            />
          </label>
          {unsaved && <Button disabled={busy} onClick={() => save(saved.choice)}>Save changes</Button>}
        </div>
      )}
      {problem && <div className="mt-3"><Problem>{problem}</Problem></div>}
    </li>
  );
}
