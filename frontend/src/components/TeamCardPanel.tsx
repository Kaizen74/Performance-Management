import { useEffect, useState } from 'react';
import { useAnalysis } from '../contexts/AnalysisContext';
import { api, message } from '../lib/api';
import { inTeam, TeamPicker, useTeams } from './TeamReviewPanel';
import { Button, CARD, Field, Problem } from './ui';

export interface TeamCard {
  title: string;
  goals: Array<{ text: string; why: string; protect: string }>;
}

export interface SavedCard {
  card: TeamCard;
  saved: boolean;
}

const WEEKS = Array.from({ length: 13 }, (_, i) => i + 1);
const EMPTY = { text: '', why: '', protect: '' };

/** One page of shared goals for a frontline team, led by the supervisor. It names nobody. */
export function TeamCardPanel() {
  const { setCurrentStep } = useAnalysis();
  const { teams, current, problem, choose } = useTeams();
  const [card, setCard] = useState<TeamCard | null>(null);
  const [saved, setSaved] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);

  const named = teams?.filter((t) => t.manager) ?? [];
  const team = current?.manager ? current : named[0];
  const manager = team?.manager;
  useEffect(() => {
    if (!manager) return;
    let cancelled = false;
    setCard(null);
    api<SavedCard>(inTeam('/team/card', manager))
      .then((found) => {
        if (cancelled) return;
        setCard(found.card.goals.length ? found.card : { ...found.card, goals: [EMPTY] });
        setSaved(found.saved);
      })
      .catch((error) => !cancelled && setFailed(message(error)));
    return () => {
      cancelled = true;
    };
  }, [manager]);

  const change = (next: TeamCard) => {
    setCard(next);
    setSaved(false);
  };
  const changeGoal = (index: number, part: Partial<TeamCard['goals'][number]>) =>
    card && change({ ...card, goals: card.goals.map((g, i) => (i === index ? { ...g, ...part } : g)) });

  const ready = !!card?.title.trim() && card.goals.every((g) => g.text.trim());
  const save = async () => {
    if (!card || !manager) return;
    setFailed(null);
    try {
      await api<SavedCard>(inTeam('/team/card', manager), { method: 'PUT', json: card });
      setSaved(true);
    } catch (error) {
      setFailed(message(error));
    }
  };

  return (
    <div className="space-y-6" data-testid="team-card">
      <div className="flex flex-wrap items-end justify-between gap-4 print:hidden">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">Team goal card</h2>
          <p className="text-slate-600 mt-1 max-w-3xl">
            For teams without a desk. Agree up to three goals you share, in your own words and any language. Print the card
            for the noticeboard, or save it as a PDF to send to phones. Leave out people's names.
          </p>
        </div>
        {team && <TeamPicker teams={named} current={team} onChoose={choose} />}
      </div>
      {(problem || failed) && <Problem>{problem ?? failed}</Problem>}
      {teams && !team && <p className={CARD}>A card needs a team. Fill in the Manager column of the goals file first.</p>}

      {card && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
          <div className={`${CARD} space-y-5 print:hidden`}>
            <Field label="Team name" maxLength={80} value={card.title} onChange={(e) => change({ ...card, title: e.target.value })} />
            {card.goals.map((goal, i) => (
              <fieldset key={i} className="border-t border-slate-200 pt-4 space-y-3">
                <legend className="sr-only">Goal {i + 1}</legend>
                <Field label={`Goal ${i + 1}`} maxLength={300} value={goal.text} onChange={(e) => changeGoal(i, { text: e.target.value })} />
                <Field label="Why it matters" maxLength={300} value={goal.why} onChange={(e) => changeGoal(i, { why: e.target.value })} />
                <Field label="What must not get worse" maxLength={300} value={goal.protect} onChange={(e) => changeGoal(i, { protect: e.target.value })} />
                {card.goals.length > 1 && (
                  <button
                    type="button" className="text-sm text-rose-800 hover:underline"
                    onClick={() => change({ ...card, goals: card.goals.filter((_, n) => n !== i) })}
                  >
                    Remove goal {i + 1}
                  </button>
                )}
              </fieldset>
            ))}
            {card.goals.length < 3 && (
              <Button kind="secondary" onClick={() => change({ ...card, goals: [...card.goals, EMPTY] })}>Add a goal</Button>
            )}
            <div className="flex flex-wrap gap-3 border-t border-slate-200 pt-5">
              <Button disabled={!ready || saved} onClick={save}>{saved ? 'Saved' : 'Save card'}</Button>
              <Button kind="outline" disabled={!ready} onClick={() => window.print()}>Print or save as PDF</Button>
            </div>
          </div>
          <CardPreview card={card} />
        </div>
      )}

      <button
        type="button" onClick={() => setCurrentStep('teamReview')}
        className="text-slate-600 hover:text-slate-800 transition-colors print:hidden"
      >
        ← Back to team review
      </button>
    </div>
  );
}

function CardPreview({ card }: { card: TeamCard }) {
  return (
    <article aria-label="The card" className="bg-white border-2 border-slate-900 rounded-lg p-6 sm:p-8 print:border-0 print:p-0" data-testid="card-preview">
      <p className="text-slate-700">Our goals</p>
      <h3 className="text-3xl print:text-2xl font-bold text-slate-900 leading-tight">{card.title}</h3>
      <ol className="mt-6 space-y-8 print:mt-4 print:space-y-5">
        {card.goals.map((goal, i) => (
          <li key={i} className="break-inside-avoid">
            <p className="text-xl print:text-lg font-semibold text-slate-900">{goal.text || '...'}</p>
            {goal.why && <p className="mt-1 print:text-sm text-slate-800">Why it matters: {goal.why}</p>}
            {goal.protect && <p className="mt-1 print:text-sm text-slate-800">This must not get worse: {goal.protect}</p>}
            <p className="mt-3 text-sm text-slate-700">Our result each week</p>
            <div className="grid grid-cols-7 mt-1 border-t border-l border-slate-400" aria-hidden="true">
              {WEEKS.map((week) => (
                <span key={week} className="h-14 print:h-11 border-b border-r border-slate-400 px-1 text-xs text-slate-600">{week}</span>
              ))}
            </div>
          </li>
        ))}
      </ol>
      <p className="mt-8 print:mt-5 pt-4 border-t border-slate-400 text-slate-900">
        Five minutes together each week: What helped? What got in the way? Who needs a hand?
      </p>
    </article>
  );
}
