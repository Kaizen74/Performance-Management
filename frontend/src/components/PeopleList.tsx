import { useState } from 'react';
import { GoalAnalysis } from '../contexts/AnalysisContext';
import { plural } from '../lib/scoring';

const PAGE = 20;
const nameOf = (a: GoalAnalysis) => a.employeeContext?.employeeName || a.fileName;

/**
 * Everyone, by name. Deliberately not a ranking: no order of merit and no
 * scores, because a list of people sorted by score is read as a verdict on them.
 */
export function PeopleList({ people, onOpen }: { people: GoalAnalysis[]; onOpen: (documentId: string) => void }) {
  const [search, setSearch] = useState('');
  const [limit, setLimit] = useState(PAGE);
  const wanted = search.trim().toLowerCase();
  const shown = [...people]
    .sort((a, b) => nameOf(a).localeCompare(nameOf(b), undefined, { numeric: true }))
    .filter((a) =>
      [nameOf(a), a.employeeContext?.jobTitle, a.employeeContext?.department].some((t) => t?.toLowerCase().includes(wanted)));

  return (
    <section className="bg-white rounded-lg shadow-sm border border-slate-200 p-6" data-testid="people-list">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-2">
        <h3 className="text-lg font-semibold text-slate-900">People</h3>
        {people.length > 8 && (
          <input
            type="search"
            aria-label="Find a person, job or department"
            placeholder="Find a person, job or department"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full sm:w-72 px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
        )}
      </div>
      <ul className="divide-y divide-slate-200">
        {shown.slice(0, limit).map((person) => {
          const goals = person.goals.length;
          const open = person.goals.filter((g) => !g.assessed || g.gaps.length > 0).length;
          const role = [person.employeeContext?.jobTitle, person.employeeContext?.department].filter(Boolean).join(', ');
          return (
            <li key={person.documentId}>
              <button
                type="button"
                onClick={() => onOpen(person.documentId)}
                className="w-full text-left py-3 px-2 -mx-2 rounded-lg flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 hover:bg-slate-50 transition-colors"
              >
                <span>
                  <span className="block font-medium text-slate-900">{nameOf(person)}</span>
                  {role && <span className="block text-sm text-slate-600">{role}</span>}
                </span>
                <span className="text-sm text-slate-700">
                  {plural(goals, 'goal')}, {open ? `${open} to talk about` : 'nothing missing'}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      {shown.length === 0 && <p className="text-slate-600 py-4">No one to show.</p>}
      {shown.length > limit && (
        <button type="button" onClick={() => setLimit(limit + 50)} className="mt-3 text-sm font-medium text-brand-primary hover:underline">
          Show more ({shown.length - limit} left)
        </button>
      )}
    </section>
  );
}
