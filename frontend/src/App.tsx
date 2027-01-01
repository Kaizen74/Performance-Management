import { ReactNode, useEffect, useState } from 'react';
import { AnalysisProvider, AnalysisStep, useAnalysis, WorkspaceState } from './contexts/AnalysisContext';
import { SessionProvider, useSession } from './contexts/SessionContext';
import { AccountsPanel } from './components/AccountsPanel';
import { APIKeyPanel } from './components/APIKeyPanel';
import { AlignmentDashboard } from './components/AlignmentDashboard';
import { AnalysisProgress } from './components/AnalysisProgress';
import { BenchmarkPanel } from './components/BenchmarkPanel';
import { CoachingPanel } from './components/CoachingPanel';
import { DocumentScorecard } from './components/DocumentScorecard';
import { DocumentUploader } from './components/DocumentUploader';
import { ExportPanel } from './components/ExportPanel';
import { GoalsTableUploader } from './components/GoalsTableUploader';
import { LineOfSightPanel } from './components/LineOfSightPanel';
import { PortfolioRecommendationsPanel } from './components/PortfolioRecommendationsPanel';
import { RecheckPanel } from './components/RecheckPanel';
import { SignInPanel } from './components/SignInPanel';
import { StrategicFrameworkView } from './components/StrategicFrameworkView';
import { TeamCardPanel } from './components/TeamCardPanel';
import { TeamReviewPanel } from './components/TeamReviewPanel';
import { Button, CARD, Problem } from './components/ui';
import { api, message } from './lib/api';

/** Everyone sees this frame. `steps` is the progress bar, which only editors need. */
function Shell({ steps, menu, children }: { steps?: ReactNode; menu?: ReactNode; children: ReactNode }) {
  return (
    <div className="min-h-screen print:min-h-0 bg-slate-50 print:bg-white">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>
      <header className="bg-white border-b border-slate-200 print:hidden">
        <div className="max-w-7xl mx-auto px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-4">
            <div>
              <h1 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">Strategic Goal Alignment Analyzer</h1>
              <p className="text-sm text-slate-600 mt-1">See how goals serve the strategy, and what to talk about</p>
            </div>
            {menu}
          </div>
          {steps && <div className="mt-4">{steps}</div>}
        </div>
      </header>
      <main id="main-content" className="max-w-7xl mx-auto px-4 py-8 sm:px-6 lg:px-8 print:p-0">{children}</main>
      <footer className="border-t border-slate-200 mt-auto print:hidden">
        <p className="max-w-7xl mx-auto px-4 py-4 text-center text-sm text-slate-600">
          SGAA. Scores describe how goals are written, not how people perform.
        </p>
      </footer>
    </div>
  );
}

type Overlay = 'accounts' | 'password' | null;

function AccountMenu({ onOpen }: { onOpen: (overlay: Overlay) => void }) {
  const { session, workspace, openWorkspace, signOut } = useSession();
  const link = 'text-sm font-medium text-brand-primary hover:underline min-h-[32px]';
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2" data-testid="account-menu">
      {session!.workspaces.length > 1 ? (
        <select
          aria-label="Workspace"
          value={workspace?.id}
          onChange={(e) => openWorkspace(e.target.value)}
          className="max-w-[16rem] px-3 py-2 text-sm bg-white border border-slate-300 rounded-lg"
        >
          {session!.workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
        </select>
      ) : (
        workspace && <span className="text-sm text-slate-700">{workspace.name}</span>
      )}
      {session!.account!.admin && (
        <button type="button" className={link} onClick={() => onOpen('accounts')}>{session!.laptop ? 'Workspaces' : 'People and workspaces'}</button>
      )}
      {!session!.laptop && (
        <>
          <button type="button" className={link} onClick={() => onOpen('password')}>Change password</button>
          <button type="button" className={link} onClick={signOut}>Sign out {session!.account!.username}</button>
        </>
      )}
    </div>
  );
}

function SignedIn() {
  const { workspace } = useSession();
  const [overlay, setOverlay] = useState<Overlay>(null);
  const menu = <AccountMenu onOpen={setOverlay} />;

  // Kept mounted underneath, so nothing typed there is lost
  const page = !workspace ? (
    <Shell menu={menu}>
      <p className={CARD}>You do not have access to a workspace yet. Ask your administrator.</p>
    </Shell>
  ) : (
    <AnalysisProvider key={workspace.id} start={workspace.role === 'manager' ? 'teamReview' : 'apiConfig'}>
      <Workspace editor={workspace.role === 'editor'} menu={menu} />
    </AnalysisProvider>
  );

  return (
    <>
      {overlay && (
        <Shell menu={menu}>
          {overlay === 'accounts'
            ? <AccountsPanel onClose={() => setOverlay(null)} />
            : <SignInPanel onDone={() => setOverlay(null)} />}
        </Shell>
      )}
      <div hidden={overlay !== null}>{page}</div>
    </>
  );
}

function Workspace({ editor, menu }: { editor: boolean; menu: ReactNode }) {
  const { currentStep, restore } = useAnalysis();
  const [ready, setReady] = useState(!editor);
  const [problem, setProblem] = useState<string | null>(null);

  // Each page starts at its top, where the warnings are
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [currentStep]);

  // Carry on where the work was left
  useEffect(() => {
    if (!editor) return;
    let cancelled = false;
    api<WorkspaceState>('/workspace')
      .then((saved) => {
        if (cancelled) return;
        restore(saved);
        setReady(true);
      })
      .catch((error) => !cancelled && setProblem(message(error)));
    return () => {
      cancelled = true;
    };
  }, [editor, restore]);

  if (!ready) {
    return (
      <Shell menu={menu}>{problem ? <Problem>{problem}</Problem> : <p role="status" className="text-slate-700">Opening the workspace...</p>}</Shell>
    );
  }
  return (
    <Shell menu={menu} steps={editor && <StepIndicator currentStep={currentStep} />}>
      {currentStep === 'apiConfig' && <APIKeyPanel />}
      {currentStep === 'uploadStrategy' && (
        <DocumentUploader
          maxFiles={5}
          title="Upload Strategy Documents"
          description="Upload your organizational vision, mission, and strategy documents (PDF, DOCX, PPTX, XLSX)"
        />
      )}
      {currentStep === 'uploadGoals' && <GoalsTableUploader />}
      {currentStep === 'processing' && <AnalysisProgress />}
      {currentStep === 'framework' && <StrategicFrameworkView />}
      {currentStep === 'portfolioRecommendations' && <PortfolioRecommendationsPanel />}
      {currentStep === 'dashboard' && <AlignmentDashboard />}
      {currentStep === 'documentDetail' && <DocumentScorecard />}
      {currentStep === 'coaching' && <CoachingPanel />}
      {currentStep === 'teamReview' && <TeamReviewPanel />}
      {currentStep === 'teamCard' && <TeamCardPanel />}
      {currentStep === 'recheck' && <RecheckPanel />}
      {currentStep === 'benchmark' && <BenchmarkPanel />}
      {currentStep === 'lineOfSight' && <LineOfSightPanel />}
      {currentStep === 'export' && <ExportPanel />}
    </Shell>
  );
}

/** Where you are, and a way back to any stage that has something in it. */
function StepIndicator({ currentStep }: { currentStep: AnalysisStep }) {
  const { strategyDocuments, goalDocuments, goalAnalyses, setCurrentStep } = useAnalysis();
  const results = goalAnalyses.length > 0;
  const steps: Array<{ label: string; analysisSteps: AnalysisStep[]; open: AnalysisStep | null }> = [
    { label: 'Setup', analysisSteps: ['apiConfig'], open: 'apiConfig' },
    { label: 'Strategy', analysisSteps: ['uploadStrategy'], open: strategyDocuments.length ? 'uploadStrategy' : null },
    { label: 'Goals', analysisSteps: ['uploadGoals'], open: goalDocuments.length ? 'uploadGoals' : null },
    { label: 'Analysis', analysisSteps: ['processing', 'framework'], open: results ? 'framework' : null },
    {
      label: 'Results',
      analysisSteps: [
        'dashboard', 'documentDetail', 'coaching', 'teamReview', 'teamCard', 'recheck', 'portfolioRecommendations', 'benchmark', 'lineOfSight',
      ],
      open: results ? 'dashboard' : null,
    },
    { label: 'Export', analysisSteps: ['export'], open: results ? 'export' : null },
  ];
  const currentIndex = steps.findIndex((s) => s.analysisSteps.includes(currentStep));
  const running = currentStep === 'processing';

  return (
    <nav aria-label="Progress">
      <ol className="flex items-center gap-1 sm:gap-2">
        {steps.map(({ label, open }, index) => {
          const done = index < currentIndex;
          const current = index === currentIndex;
          return (
            <li key={label} className="flex items-center">
              <button
                type="button"
                disabled={!open || running || (current && open === currentStep)}
                onClick={() => open && setCurrentStep(open)}
                aria-current={current ? 'step' : undefined}
                className="flex items-center rounded-full enabled:hover:underline disabled:cursor-default"
              >
                <span
                  className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium tabular-nums ${
                    current ? 'bg-brand-primary text-white ring-2 ring-brand-primary ring-offset-2'
                      : done ? 'bg-brand-primary text-white' : 'bg-slate-200 text-slate-700'}`}
                >
                  {/* Completed steps read as done without relying on color */}
                  <span aria-hidden="true">{done ? '✓' : index + 1}</span>
                </span>
                <span className={`ml-2 text-sm max-lg:sr-only ${current ? 'font-semibold text-slate-900' : 'text-slate-700'}`}>{label}</span>
                <span className="sr-only">{done ? ', completed' : current ? ', current step' : ', upcoming step'}</span>
              </button>
              {index < steps.length - 1 && (
                <span aria-hidden="true" className={`w-4 lg:w-8 h-0.5 mx-1 lg:mx-2 ${done ? 'bg-brand-primary' : 'bg-slate-200'}`} />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

function Gate() {
  const { session, problem, refresh } = useSession();
  if (session?.account && !session.account.mustChangePassword) return <SignedIn key={session.account.username} />;
  return (
    <Shell>
      {session?.laptop ? (
        <p className={`${CARD} max-w-md mx-auto`}>To open your work, double-click "Start SGAA" on your computer. It opens this page for you.</p>
      ) : session ? <SignInPanel /> : problem ? (
        <div className="max-w-md mx-auto space-y-4">
          <Problem>{problem}</Problem>
          <Button onClick={refresh}>Try again</Button>
        </div>
      ) : <p role="status" className="text-slate-700 text-center">Opening...</p>}
    </Shell>
  );
}

export default function App() {
  return (
    <SessionProvider>
      <Gate />
    </SessionProvider>
  );
}
