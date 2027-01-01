import { useState } from 'react';
import { useAnalysis } from '../contexts/AnalysisContext';
import { apiDownload, message } from '../lib/api';
import { plural } from '../lib/scoring';
import { Button, CARD, Problem } from './ui';

const REPORTS = [
  {
    kind: 'excel',
    title: 'Excel workbook',
    use: 'For working through the details',
    file: 'strategic_goal_alignment_analysis.xlsx',
    contents: [
      'Summary and results for each person',
      'Every goal, its link and the quoted words',
      'Line of sight, KPI owners and shared work',
      'Questions for each conversation',
      'KPIs that nobody has picked up',
    ],
  },
  {
    kind: 'pdf',
    title: 'PDF summary',
    use: 'For presenting to leaders',
    file: 'strategic_goal_alignment_report.pdf',
    contents: [
      'Key figures and goals by link to the strategy',
      'Charts of the goals behind each KPI, and the teams they come from',
      'Line of sight and KPI owners',
      'A list of people by name, without scores',
      'Questions for the first five people coached',
    ],
  },
] as const;

export function ExportPanel() {
  const { goalAnalyses, setCurrentStep } = useAnalysis();
  const [working, setWorking] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const download = async ({ kind, file }: (typeof REPORTS)[number]) => {
    setWorking(kind);
    setProblem(null);
    try {
      await apiDownload(`/export/${kind}`, file, { method: 'POST' });
    } catch (error) {
      setProblem(message(error));
    }
    setWorking(null);
  };

  return (
    <div className="space-y-6" data-testid="export-panel">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Export reports</h2>
        <p className="text-slate-600 mt-1 max-w-3xl">
          {goalAnalyses.length
            ? `Results for ${plural(goalAnalyses.length, 'person', 'people')}. Both files contain names, so share them only with people who may see individual goals.`
            : 'Run an analysis first. The reports are made from those results.'}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {REPORTS.map((report) => (
          <section key={report.kind} className={`${CARD} flex flex-col`}>
            <h3 className="text-lg font-semibold text-slate-900">{report.title}</h3>
            <p className="text-sm text-slate-600 mt-1">{report.use}</p>
            <ul className="text-sm text-slate-700 list-disc pl-5 space-y-1 my-4 flex-1">
              {report.contents.map((line) => <li key={line}>{line}</li>)}
            </ul>
            <Button
              disabled={!goalAnalyses.length || working !== null}
              onClick={() => download(report)}
              data-testid={`export-${report.kind}-button`}
            >
              {working === report.kind ? 'Preparing...' : `Download ${report.title}`}
            </Button>
          </section>
        ))}
      </div>

      {problem && <Problem>{problem}</Problem>}
      <button type="button" onClick={() => setCurrentStep('dashboard')} className="text-slate-600 hover:text-slate-800 transition-colors">
        ← Back to Dashboard
      </button>
    </div>
  );
}
