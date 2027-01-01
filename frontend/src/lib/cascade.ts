import type { CascadeGoal, CascadeKpi, StepLabel } from '../contexts/AnalysisContext';

// The reports use the same words (backend/exports/notes.py). Every status has a symbol as well as a colour.
export const STEP_LABELS: Record<StepLabel, { label: string; symbol: string; style: string; meaning: string }> = {
  translated: { label: 'Translated', symbol: '●', style: 'bg-teal-50 text-teal-800 border-teal-200', meaning: 'Shows its own part in the goal above' },
  copied: { label: 'Copied down', symbol: '❐', style: 'bg-orange-50 text-orange-800 border-orange-200', meaning: 'Repeats the goal above' },
  drifted: { label: 'Drifted', symbol: '◐', style: 'bg-amber-50 text-amber-800 border-amber-200', meaning: 'Does not show how it moves what is above' },
  unlinked: { label: 'Unlinked', symbol: '○', style: 'bg-slate-100 text-slate-700 border-slate-300', meaning: 'Connects to nothing above' },
  not_checked: { label: 'Not checked', symbol: '?', style: 'bg-white text-slate-700 border-slate-300', meaning: 'Could not be read' },
};

export const KPI_LABELS: Record<CascadeKpi['status'], { label: string; symbol: string }> = {
  owned: { label: 'One owner', symbol: '●' },
  several_owners: { label: 'Several owners', symbol: '◐' },
  no_owner: { label: 'No owner', symbol: '▼' },
  untouched: { label: "In nobody's goals", symbol: '○' },
  role_not_recorded: { label: 'Owner not recorded', symbol: '○' },
};

export const ROLE_LABELS = { own: 'Owns', contribute: 'Contributes', monitor: 'Monitors' } as const;

/** "103 → 101 (E005) → F1" */
export function trailText(goal: CascadeGoal): string {
  return [goal.code || goal.goalId, ...goal.trail.map((s) => (s.owner ? `${s.id} (${s.owner})` : s.id))].join(' → ');
}
