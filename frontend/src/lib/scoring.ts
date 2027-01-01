import type { Criterion, GoalAnalysis, LinkStrength, Quadrant } from '../contexts/AnalysisContext';

// Each status pairs a colour with a symbol and a word, so none relies on colour alone.
export const LINK_LABELS: Record<LinkStrength, { label: string; symbol: string; style: string }> = {
  direct: { label: 'Direct link', symbol: '●', style: 'bg-teal-50 text-teal-800 border-teal-200' },
  partial: { label: 'Partial link', symbol: '◐', style: 'bg-amber-50 text-amber-800 border-amber-200' },
  none: { label: 'No link found', symbol: '○', style: 'bg-slate-100 text-slate-700 border-slate-300' },
};

export const CRITERIA: Array<{ key: Criterion; label: string }> = [
  { key: 'specific', label: 'Specific' },
  { key: 'measurable', label: 'Has a target' },
  { key: 'timeBound', label: 'Has a date' },
  { key: 'outcome', label: 'States a result' },
];

export const QUADRANTS: Array<{ key: Quadrant; plural: string; meaning: string; style: string }> = [
  { key: 'Strategic Driver', plural: 'Strategic Drivers', meaning: 'Linked, states a result', style: 'bg-teal-50 border-teal-200 text-teal-800' },
  { key: 'Busy Work Trap', plural: 'Busy Work Traps', meaning: 'Linked, describes an activity', style: 'bg-amber-50 border-amber-200 text-amber-800' },
  { key: 'Rogue Project', plural: 'Rogue Projects', meaning: 'States a result, no link found', style: 'bg-orange-50 border-orange-200 text-orange-800' },
  { key: 'Distraction', plural: 'Distractions', meaning: 'No link found, no result stated', style: 'bg-slate-100 border-slate-200 text-slate-800' },
];

/** The same wording the server and the reports use. */
export function coherenceVerdict(score: number): string {
  if (score >= 80) return 'Mostly strategy-linked results';
  if (score >= 50) return 'Linked, but light on results';
  return 'Weak link to the strategy';
}

export function countQuadrants(analyses: GoalAnalysis[]): Record<Quadrant, number> {
  const counts = { 'Strategic Driver': 0, 'Busy Work Trap': 0, 'Rogue Project': 0, Distraction: 0 };
  for (const a of analyses) {
    for (const { key } of QUADRANTS) counts[key] += a.coherenceIndex.quadrantDistribution[key];
  }
  return counts;
}

export function average(values: number[]): number {
  return values.length ? Math.round(values.reduce((sum, v) => sum + v, 0) / values.length) : 0;
}

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
