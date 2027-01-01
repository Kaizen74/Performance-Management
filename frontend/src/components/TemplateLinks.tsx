import { apiLink } from '../lib/api';

/** Downloads for people who do not have a file in a layout the app reads. */
export function TemplateLinks({ kind }: { kind: 'strategy' | 'goals' }) {
  const button =
    'inline-flex items-center px-4 py-2 rounded-lg border text-sm font-medium transition-colors';
  return (
    <section aria-label="Template" className="mb-6 bg-slate-50 border border-slate-200 rounded-lg p-5">
      <h3 className="font-semibold text-slate-900">
        {kind === 'strategy' ? 'Start with the strategy template' : 'Start with the goals template'}
      </h3>
      <p className="text-sm text-slate-600 mt-1">
        Fill it in, save it as Excel and upload it below. The filled-in example shows a made-up company, and you can
        upload it as it is to try the app.
      </p>
      <div className="flex flex-wrap gap-3 mt-4">
        <a
          href={apiLink(`/templates/${kind}`)}
          download
          className={`${button} border-brand-primary text-brand-primary bg-white hover:bg-brand-subtle`}
        >
          Download blank template
        </a>
        <a
          href={apiLink(`/templates/${kind}?example=true`)}
          download
          className={`${button} border-slate-300 text-slate-700 bg-white hover:bg-slate-100`}
        >
          Download filled-in example
        </a>
      </div>
    </section>
  );
}
