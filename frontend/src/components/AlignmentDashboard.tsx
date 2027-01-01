import { useState } from 'react';
import { AnalysisStep, useAnalysis } from '../contexts/AnalysisContext';
import { CoverageBars } from './charts/CoverageBars';
import { ScoringNote } from './ScoringNote';
import { PeopleList } from './PeopleList';
import {
  categorizeSeniority,
  SENIORITY_LABELS,
  SENIORITY_FILTER_ORDER,
  type SeniorityFilter,
} from '../lib/seniority';
import { LINK_LABELS, QUADRANTS, average, coherenceVerdict, countQuadrants, plural } from '../lib/scoring';

export function AlignmentDashboard() {
  const {
    goalAnalyses: allAnalyses,
    failedAnalyses,
    strategicFramework,
    setCurrentStep,
    selectDocument,
    calculateTier,
  } = useAnalysis();

  // Seniority filter state
  const [seniorityFilter, setSeniorityFilter] = useState<SeniorityFilter>('all');

  // Apply seniority filter
  const analyses = seniorityFilter === 'all'
    ? allAnalyses
    : allAnalyses.filter(a => {
        const seniority = a.employeeContext?.seniorityLevel;
        return categorizeSeniority(seniority) === seniorityFilter;
      });

  // Count employees by seniority for filter badges
  const seniorityCounts: Record<SeniorityFilter, number> = {
    all: allAnalyses.length,
    senior_management: 0,
    team_leader: 0,
    individual_contributor: 0,
    unspecified: 0,
  };
  allAnalyses.forEach((a) => {
    seniorityCounts[categorizeSeniority(a.employeeContext?.seniorityLevel)] += 1;
  });

  // Only offer buckets that actually contain employees, so the filter row
  // never shows a dead "Seniority not stated" chip for a clean upload.
  const availableFilters = SENIORITY_FILTER_ORDER.filter(
    (f) => f === 'all' || seniorityCounts[f] > 0
  );

  const avgAlignment = average(analyses.map((a) => a.overallAlignmentScore));
  const avgQuality = average(analyses.map((a) => a.overallQualityScore));
  const avgCoherence = average(analyses.map((a) => a.coherenceIndex.score));
  const overallTier = calculateTier(avgAlignment, avgQuality);

  // A KPI counts as covered once, however many people's goals link to it
  const linkedIds = new Set(analyses.flatMap((a) => a.goals.flatMap((g) => g.alignedObjectives)));
  const perspectives = strategicFramework?.strategicPerspectives;
  const coverage = [
    { perspective: 'Financial', objectives: perspectives?.financial.objectives },
    { perspective: 'Customer', objectives: perspectives?.customer.objectives },
    { perspective: 'Internal Process', objectives: perspectives?.internalProcess.objectives },
    { perspective: 'Learning & Growth', objectives: perspectives?.learningGrowth.objectives },
  ].map(({ perspective, objectives = [] }) => ({
    perspective,
    covered: objectives.filter((o) => linkedIds.has(o.id)).length,
    total: objectives.length,
  }));

  const allGoals = analyses.flatMap((a) => a.goals).filter((g) => g.assessed);
  const byLink = (['direct', 'partial', 'none'] as const).map((strength) => ({
    ...LINK_LABELS[strength], count: allGoals.filter((g) => g.linkStrength === strength).length,
  }));

  const quadrants = countQuadrants(analyses);
  const totalGoals = Object.values(quadrants).reduce((sum, n) => sum + n, 0);
  const unsaid = analyses.flatMap((a) => a.goals).filter((g) => g.reachesUnsaid).length;
  const unlinked = quadrants['Rogue Project'] + quadrants.Distraction - unsaid;
  const actions = [
    quadrants['Busy Work Trap'] > 0 &&
      `Ask what result is expected from the ${plural(quadrants['Busy Work Trap'], 'goal that describes', 'goals that describe')} an activity.`,
    unsaid > 0 &&
      `Reword ${plural(unsaid, 'goal')} so that the link to a KPI shows in the goal itself.`,
    unlinked > 0 &&
      `Agree which KPI or priority ${unlinked === 1 ? 'the unlinked goal' : `each of the ${unlinked} unlinked goals`} supports, or whether to drop it.`,
  ].filter(Boolean);

  const handleSelectDocument = (docId: string) => {
    selectDocument(docId);
    setCurrentStep('documentDetail');
  };

  if (allAnalyses.length === 0) {
    return (
      <div
        className="max-w-xl mx-auto bg-white rounded-lg shadow-sm border border-slate-200 p-8 text-center"
        data-testid="alignment-dashboard"
      >
        <h2 className="text-xl font-semibold text-slate-900">No results yet</h2>
        <p className="text-slate-600 mt-2 mb-6">
          Upload your strategy and a goals file. This page then shows which goals serve the strategy and which
          KPIs nobody has picked up.
        </p>
        <button
          type="button"
          onClick={() => setCurrentStep('uploadStrategy')}
          className="px-4 py-2 bg-brand-primary text-white rounded-lg hover:bg-brand-hover transition-colors"
        >
          Upload your strategy
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="alignment-dashboard">
      {failedAnalyses.length > 0 && (
        <div role="alert" className="bg-amber-50 border border-amber-300 rounded-lg px-4 py-3 text-sm text-slate-800">
          <p className="font-medium">
            <span aria-hidden="true">⚠ </span>
            {plural(failedAnalyses.length, 'person', 'people')} could not be analysed and{' '}
            {failedAnalyses.length === 1 ? 'is' : 'are'} missing from these results
          </p>
          <ul className="mt-1">
            {failedAnalyses.map((a) => <li key={a.documentId}>{a.employeeContext?.employeeName || a.fileName}: {a.error}</li>)}
          </ul>
        </div>
      )}

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
          <p className="text-sm text-slate-500 mb-1">Employees</p>
          <p className="text-3xl font-bold text-slate-900">{analyses.length}</p>
        </div>
        <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
          <p className="text-sm text-slate-500 mb-1">Average Alignment</p>
          <p className="text-3xl font-bold text-slate-900">{avgAlignment}</p>
        </div>
        <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
          <p className="text-sm text-slate-500 mb-1">Average Goal Quality</p>
          <p className="text-3xl font-bold text-slate-900">{avgQuality}</p>
        </div>
        <div
          className={`
            rounded-lg shadow-sm border p-6
            ${overallTier.tier === 'high'
              ? 'bg-teal-50 border-teal-200'
              : overallTier.tier === 'moderate'
              ? 'bg-amber-50 border-amber-200'
              : 'bg-rose-50 border-rose-200'
            }
          `}
        >
          <p className="text-sm text-slate-500 mb-1">Overall</p>
          <p
            className={`
              text-xl font-bold
              ${overallTier.tier === 'high'
                ? 'text-teal-700'
                : overallTier.tier === 'moderate'
                ? 'text-amber-700'
                : 'text-rose-700'
              }
            `}
          >
            {overallTier.label}
          </p>
        </div>
      </div>

      <ScoringNote />

      {/* Goals are counted here, not people, so nobody is put in a band */}
      <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
        <h3 className="text-lg font-semibold text-slate-900 mb-4">Goals by link to the strategy</h3>
        <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {byLink.map(({ label, symbol, count }, i) => (
            <div key={label}>
              <div className="flex items-center justify-between mb-1 text-sm">
                <dt className="text-slate-700"><span aria-hidden="true">{symbol} </span>{label}</dt>
                <dd className="font-medium text-slate-900 tabular-nums">{count} of {allGoals.length}</dd>
              </div>
              <div className="w-full h-4 bg-slate-100 rounded-full overflow-hidden" aria-hidden="true">
                <div
                  className={`h-full rounded-full ${['bg-teal-500', 'bg-amber-400', 'bg-slate-400'][i]}`}
                  style={{ width: `${(100 * count) / Math.max(allGoals.length, 1)}%` }}
                />
              </div>
            </div>
          ))}
        </dl>
      </div>

      {/* Portfolio Coherence Summary */}
      {totalGoals > 0 && (
        <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
          <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 mb-4">
            <h3 className="text-lg font-semibold text-slate-900">Portfolio Strategy Coherence</h3>
            <p className="text-slate-700">
              <span className="text-2xl font-bold text-slate-900 tabular-nums">{avgCoherence}</span> out of 100.{' '}
              {coherenceVerdict(avgCoherence)}
            </p>
          </div>

          <dl className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {QUADRANTS.map(({ key, plural: name, meaning, style }) => (
              <div key={key} className={`border rounded-lg p-4 ${style}`}>
                <dt className="text-sm font-medium">{name}</dt>
                <dd className="text-2xl font-bold tabular-nums">
                  {quadrants[key]}
                  <span className="text-sm font-normal"> of {totalGoals}</span>
                </dd>
                <dd className="text-xs mt-1">{meaning}</dd>
              </div>
            ))}
          </dl>

          <h4 className="text-sm font-semibold text-slate-900 mt-6 mb-2">Next steps</h4>
          {actions.length > 0 ? (
            <ol className="text-sm text-slate-700 space-y-1 list-decimal pl-5">
              {actions.map((action) => <li key={String(action)}>{action}</li>)}
            </ol>
          ) : (
            <p className="text-sm text-slate-700">
              No gaps were found in the wording. Check that each goal is realistic and right for the role.
            </p>
          )}
        </div>
      )}

      {/* Seniority Filter */}
      <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div
            className="flex flex-wrap items-center gap-2"
            role="group"
            aria-label="Filter employees by seniority"
          >
            <span className="text-sm font-medium text-slate-700">Filter by seniority</span>
            {availableFilters.map((filter) => {
              const isActive = seniorityFilter === filter;
              return (
                <button
                  key={filter}
                  type="button"
                  onClick={() => setSeniorityFilter(filter)}
                  aria-pressed={isActive}
                  className={`
                    inline-flex items-center min-h-[44px] sm:min-h-0 px-3 py-1.5 rounded-full
                    text-sm font-medium transition-colors
                    focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-primary
                    focus-visible:ring-offset-2
                    ${isActive
                      ? 'bg-brand-primary text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }
                  `}
                >
                  {SENIORITY_LABELS[filter]}
                  <span className={`ml-1.5 px-1.5 py-0.5 rounded-full text-xs tabular-nums ${
                    isActive ? 'bg-white/25 text-white' : 'bg-slate-200 text-slate-600'
                  }`}>
                    {seniorityCounts[filter]}
                  </span>
                </button>
              );
            })}
          </div>
          {seniorityFilter !== 'all' && (
            <button
              type="button"
              onClick={() => setSeniorityFilter('all')}
              className="text-sm text-brand-primary hover:underline focus:outline-none
                         focus-visible:ring-2 focus-visible:ring-brand-primary
                         focus-visible:ring-offset-2 rounded"
            >
              Clear filter
            </button>
          )}
        </div>
        {seniorityCounts.unspecified > 0 && (
          <p className="mt-3 text-xs text-slate-500">
            {seniorityCounts.unspecified} of {allAnalyses.length} employees have no
            seniority recorded in the upload. They are grouped under
            “{SENIORITY_LABELS.unspecified}” and are counted the same way in the Excel export.
          </p>
        )}
        {seniorityFilter !== 'all' && analyses.length === 0 && (
          <p className="mt-3 text-sm text-amber-700 bg-amber-50 border border-amber-200 px-3 py-2 rounded">
            No employees in “{SENIORITY_LABELS[seniorityFilter]}”. Clear the filter to see everyone.
          </p>
        )}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6 items-start">
        <div className="lg:col-span-2"><CoverageBars data={coverage} /></div>
        <div className="lg:col-span-3">
          <PeopleList people={analyses} onOpen={handleSelectDocument} />
        </div>
      </div>

      <nav aria-label="What to do with these results" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {NEXT.map(({ step, title, text }) => (
          <button
            key={step}
            type="button"
            onClick={() => setCurrentStep(step)}
            className="text-left bg-white rounded-lg border border-slate-200 p-5 hover:border-brand-primary hover:bg-brand-subtle transition-colors"
          >
            <span className="block font-semibold text-brand-primary">{title}</span>
            <span className="block text-sm text-slate-600 mt-1">{text}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}

const NEXT: Array<{ step: AnalysisStep; title: string; text: string }> = [
  { step: 'teamReview', title: 'Team Reviews', text: 'What each manager should ask, and what was agreed' },
  { step: 'lineOfSight', title: 'Line of Sight', text: 'How goals connect, and who owns each KPI' },
  { step: 'recheck', title: 'Quarterly Check', text: 'Save today, and see what moved since last time' },
  { step: 'portfolioRecommendations', title: 'Group Summary', text: 'Themes, gaps and actions for the whole group' },
  { step: 'framework', title: 'Strategic Framework', text: 'The KPIs and priorities the app read' },
  { step: 'export', title: 'Export Reports', text: 'Excel for details, PDF for leaders' },
];
