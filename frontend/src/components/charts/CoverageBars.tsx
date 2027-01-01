interface CoverageBarsProps {
  data: Array<{ perspective: string; covered: number; total: number }>;
}

/** How many of the strategy's KPIs and priorities appear in at least one goal. */
export function CoverageBars({ data }: CoverageBarsProps) {
  return (
    <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6" data-testid="coverage-bars">
      <h3 className="text-lg font-semibold text-slate-900">Strategic Coverage</h3>
      <p className="text-sm text-slate-500 mt-1 mb-6">
        KPIs and priorities that at least one goal links to
      </p>
      <dl className="space-y-5">
        {data.map(({ perspective, covered, total }) => (
          <div key={perspective}>
            <div className="flex items-baseline justify-between mb-1.5">
              <dt className="text-sm text-slate-700">{perspective}</dt>
              <dd className="text-sm font-medium text-slate-900 tabular-nums">
                {total > 0 ? `${covered} of ${total}` : <span className="text-slate-500">None in this strategy</span>}
              </dd>
            </div>
            <div className="h-2.5 bg-slate-100 rounded-full overflow-hidden" aria-hidden="true">
              <div
                className="h-full bg-brand-primary rounded-full"
                style={{ width: `${total > 0 ? (covered / total) * 100 : 0}%` }}
              />
            </div>
          </div>
        ))}
      </dl>
    </div>
  );
}
