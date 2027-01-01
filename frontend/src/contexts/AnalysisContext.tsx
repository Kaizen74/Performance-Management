import { createContext, useContext, useState, useCallback, ReactNode } from 'react';

// Types
export interface ProcessedDocument {
  documentId: string;
  fileName: string;
  documentType: 'strategy' | 'goals';
  metadata?: { pageCount: number; wordCount: number };
}

export interface StrategicObjective {
  id: string;
  objective: string;
  keyMeasures: string[];
  strategicThemes: string[];
}

export interface StrategicFramework {
  // Strategy scope - indicates if this is organization-wide or team/department specific
  strategyScope?: 'organization' | 'department' | 'team';
  // Entity name for team/department strategies (null for organization-wide)
  scopeEntity?: string | null;
  organizationalPurpose: {
    vision: string;
    mission: string;
    values: string[];
  };
  strategicPerspectives: {
    financial: { objectives: StrategicObjective[] };
    customer: { objectives: StrategicObjective[] };
    internalProcess: { objectives: StrategicObjective[] };
    learningGrowth: { objectives: StrategicObjective[] };
  };
  strategicThemes: Array<{
    themeId: string;
    name: string;
    description: string;
    linkedObjectives: string[];
  }>;
  keyPerformanceRequirements: Array<{
    id: string;
    requirement: string;
    perspective: string;
    priority: string;
    linkedObjectiveIds: string[];
  }>;
  metadata?: {
    frameworkId: string;
    analysisTimestamp: string;
  };
}

export type Quadrant = 'Strategic Driver' | 'Busy Work Trap' | 'Rogue Project' | 'Distraction';
export type LinkStrength = 'direct' | 'partial' | 'none';
export type Criterion = 'specific' | 'measurable' | 'timeBound' | 'outcome';

export interface CoherenceIndex {
  score: number;
  verdict: string;
  quadrantDistribution: Record<Quadrant, number>;
  pillarCoverage: {
    totalPillars: number;
    coveredPillars: string[];
    uncoveredPillars: string[];
    coveragePercentage: number;
  };
}

/** A link between a goal and a KPI or priority, with the words that prove it. */
export interface GoalLink {
  itemId: string;
  itemText: string;
  perspective: string;
  strength: LinkStrength;
  goalQuote: string;
  strategyQuote: string;
  reason: string;
}

export interface AnalysedGoal {
  goalId: string;
  goalText: string;
  weight?: number | null;
  category?: string;
  /** false when the text could not be read; such goals are left out of averages */
  assessed: boolean;
  alignmentScore: number;
  qualityScore: number;
  linkStrength: LinkStrength;
  alignedObjectives: string[];
  links: GoalLink[];
  criteria: Partial<Record<Criterion, { met: boolean; quote: string; reason: string }>>;
  alignmentRationale: string;
  gaps: string[];
  /** A KPI it reaches by the connections recorded, though its own words do not show it */
  reachesUnsaid: string | null;
  quadrantClassification: {
    quadrant: Quadrant;
    points: number;
    description: string;
    isLinked: boolean;
    statesResult: boolean;
  } | null;
}

export interface GoalAnalysis {
  documentId: string;
  fileName: string;
  /** set only when this person's goals could not be analysed at all */
  error?: string;
  overallAlignmentScore: number;
  overallQualityScore: number;
  coherenceIndex: CoherenceIndex;
  strategicNarrative: {
    alignmentNarrative: string;
    rigorNarrative: string;
    orphanCheck: string;
  };
  employeeContext?: {
    employeeName: string;
    jobTitle?: string;
    department?: string;
    seniorityLevel?: string;
  };
  goals: AnalysedGoal[];
  strategicCoverage: Record<string, { covered: number; total: number; percentage: number }>;
  recommendations: string[];
  weightBasis: 'weighted' | 'equal';
  unassessedGoals: number;
  notes: string[];
  scoring: { method: 'builtin' | 'claude'; model: string | null; rubricVersion: string };
}

export interface CoachingGoal {
  goalId: string;
  goalText: string;
  strengths: string[];
  gaps: string[];
  questions: string[];
  links: Array<{ itemId: string; itemText: string }>;
}

/** Questions for one person. The app never writes the goal. */
export interface CoachingSet {
  documentId: string;
  goals: CoachingGoal[];
  createdAt: string;
}

export interface Agreement {
  betweenRaters: number | null;
  appWithRaters: number | null;
  betweenRatersExact: number;
  appWithRatersExact: number;
}

/** How closely the app agrees with two HR raters. */
export interface BenchmarkResult {
  rated: number;
  status: 'too_few' | 'raters_disagree' | 'not_ready' | 'ready';
  message: string;
  threshold: number;
  links: Agreement;
  results: Agreement;
  sameItem: { agreedByRaters: number; appFoundIt: number };
  toReview: Array<{ ref: string; goal: string; raters: LinkStrength; app: LinkStrength }>;
}

export interface ClaudeModel {
  id: string;
  name: string;
  note: string;
  /** US dollars per million tokens; null when not known */
  inputPrice: number | null;
  outputPrice: number | null;
  keepsData: boolean;
}

export type StepLabel = 'translated' | 'copied' | 'drifted' | 'unlinked' | 'not_checked';

/** One goal and how it connects to what is above it. */
export interface CascadeGoal {
  key: string;
  documentId: string;
  goalId: string;
  code: string;
  owner: string;
  manager: string;
  text: string;
  role: 'own' | 'contribute' | 'monitor' | null;
  because: string;
  guardrail: string;
  parent: { type: 'goal' | 'kpi'; id: string; key: string | null; text: string; owner: string | null; stated: boolean } | null;
  label: StepLabel;
  reason: string;
  explainedByOwner: boolean;
  proof: { goalQuote: string; parentQuote: string; reason: string } | null;
  trail: Array<{ type: 'goal' | 'kpi'; id: string; text: string; owner: string | null }>;
  lineOfSight: 'clear' | 'weak' | 'broken';
  kpi: string | null;
  suggestion: { id: string; text: string; owner: string } | null;
  guardrailAdvice: string | null;
}

export interface CascadeKpi {
  id: string;
  text: string;
  perspective: string;
  status: 'owned' | 'several_owners' | 'no_owner' | 'untouched' | 'role_not_recorded';
  owners: string[];
  contributors: string[];
  monitors: string[];
  roleNotStated: string[];
  goals: string[];
}

export interface Cascade {
  /** Which of the optional columns the goals file used */
  recorded: { parents: boolean; roles: boolean; partners: boolean };
  summary: {
    goals: number;
    reachStrategy: number;
    labels: Record<StepLabel, number>;
    checked: number;
    kpis: number;
    kpisWithOneOwner: number;
    kpisUntouched: number;
    confirmedPartnerships: number;
    unconfirmedPartnerships: number;
    guardrailsMissing: number;
  };
  goals: CascadeGoal[];
  kpis: CascadeKpi[];
  partnerships: Array<{ from: string; to: string; status: 'confirmed' | 'one_sided'; goals: string[] }>;
  issues: Array<{ goal: string; owner: string; text: string }>;
  /** Set when some steps could not be read, for example because Anthropic was busy */
  problem: string | null;
}

/** How far a background analysis has got */
export interface RunState {
  status: 'none' | 'waiting' | 'running' | 'done' | 'failed' | 'stopped' | 'interrupted';
  stage: 'strategy' | 'goals' | 'cascade' | null;
  done: number;
  total: number;
  error: string | null;
  startedBy: string | null;
  /** True when some people are already read and need not be read again */
  canContinue: boolean;
}

/** Everything the server has saved for this workspace */
export interface WorkspaceState {
  strategyDocuments: ProcessedDocument[];
  goalDocuments: ProcessedDocument[];
  framework: StrategicFramework | null;
  analyses: GoalAnalysis[];
  cascade: Cascade | null;
  coaching: Record<string, CoachingSet>;
  benchmark: BenchmarkResult | null;
  run: RunState;
}

export type AnalysisStep =
  | 'apiConfig'
  | 'uploadStrategy'
  | 'uploadGoals'
  | 'processing'
  | 'framework'
  | 'portfolioRecommendations'
  | 'dashboard'
  | 'documentDetail'
  | 'coaching'
  | 'teamReview'
  | 'teamCard'
  | 'recheck'
  | 'benchmark'
  | 'lineOfSight'
  | 'export';

interface AnalysisState {
  /** Empty means the built-in checker. Kept in memory only, so it is gone when the tab closes. */
  apiKey: string;
  /** The Claude model that reads the goals. Null with the built-in checker. */
  model: ClaudeModel | null;
  /** False after opening saved work, because the key and choice are never saved */
  readerChosen: boolean;
  /** Where the Setup screen leads */
  afterSetup: AnalysisStep;
  /** True when the progress screen should start a run, not only follow one */
  runRequested: boolean;
  strategyDocuments: ProcessedDocument[];
  goalDocuments: ProcessedDocument[];
  strategicFramework: StrategicFramework | null;
  goalAnalyses: GoalAnalysis[];
  /** People whose goals could not be analysed, and why */
  failedAnalyses: GoalAnalysis[];
  cascade: Cascade | null;
  benchmark: BenchmarkResult | null;
  coaching: Map<string, CoachingSet>;
  /** The manager whose team is on screen */
  teamManager: string | null;
  currentStep: AnalysisStep;
  selectedDocumentId: string | null;
}

interface AnalysisContextType extends AnalysisState {
  setReader: (apiKey: string, model: ClaudeModel | null) => void;
  addStrategyDocument: (doc: ProcessedDocument) => void;
  /** Replaces the previous file, as the server does */
  setGoalDocuments: (docs: ProcessedDocument[]) => void;
  removeDocument: (docId: string) => void;
  /** Shows what the server has saved */
  restore: (saved: WorkspaceState, step?: AnalysisStep) => void;
  /** Sends people to Setup if nobody has chosen who reads the goals. True if it did. */
  needReader: (anyway?: boolean) => boolean;
  requestRun: (requested: boolean) => void;
  setBenchmark: (result: BenchmarkResult) => void;
  addCoaching: (found: CoachingSet) => void;
  setTeamManager: (manager: string) => void;
  setCurrentStep: (step: AnalysisStep) => void;
  selectDocument: (docId: string | null) => void;
  calculateTier: (alignmentScore: number, qualityScore: number) => {
    tier: 'high' | 'moderate' | 'low';
    color: string;
    label: string;
    composite: number;
  };
}

// Earlier versions saved the key in the browser. Remove any copy left behind.
try {
  localStorage.removeItem('sgaa_api_key');
} catch {
  // storage is blocked, so there is nothing to remove
}

const initialState: AnalysisState = {
  apiKey: '',
  model: null,
  readerChosen: false,
  afterSetup: 'uploadStrategy',
  runRequested: false,
  strategyDocuments: [],
  goalDocuments: [],
  strategicFramework: null,
  goalAnalyses: [],
  failedAnalyses: [],
  cascade: null,
  benchmark: null,
  coaching: new Map(),
  teamManager: null,
  currentStep: 'apiConfig',
  selectedDocumentId: null,
};

const AnalysisContext = createContext<AnalysisContextType | undefined>(undefined);

/** `start` is the first screen: managers begin with their team's review. */
export function AnalysisProvider({ children, start = 'apiConfig' }: { children: ReactNode; start?: AnalysisStep }) {
  const [state, setState] = useState<AnalysisState>({ ...initialState, currentStep: start });

  const setReader = useCallback((apiKey: string, model: ClaudeModel | null) => {
    setState(prev => ({
      ...prev, apiKey, model, readerChosen: true, currentStep: prev.afterSetup, afterSetup: 'uploadStrategy',
      runRequested: prev.afterSetup === 'processing',
    }));
  }, []);

  const addStrategyDocument = useCallback((doc: ProcessedDocument) => {
    setState(prev => ({
      ...prev,
      strategyDocuments: [...prev.strategyDocuments, doc],
    }));
  }, []);

  const setGoalDocuments = useCallback((docs: ProcessedDocument[]) => {
    setState(prev => ({ ...prev, goalDocuments: docs }));
  }, []);

  const removeDocument = useCallback((docId: string) => {
    setState(prev => ({
      ...prev,
      strategyDocuments: prev.strategyDocuments.filter(d => d.documentId !== docId),
    }));
  }, []);

  const restore = useCallback((saved: WorkspaceState, step?: AnalysisStep) => {
    const running = saved.run.status === 'running' || saved.run.status === 'waiting';
    setState(prev => ({
      ...prev,
      strategyDocuments: saved.strategyDocuments,
      goalDocuments: saved.goalDocuments,
      strategicFramework: saved.framework,
      goalAnalyses: saved.analyses.filter(a => !a.error),
      failedAnalyses: saved.analyses.filter(a => a.error),
      cascade: saved.cascade,
      coaching: new Map(Object.entries(saved.coaching)),
      benchmark: saved.benchmark,
      selectedDocumentId: null,
      currentStep: step ?? (
        running || (saved.run.canContinue && !saved.analyses.length) ? 'processing' : saved.analyses.length ? 'dashboard' : 'apiConfig'),
    }));
  }, []);

  const needReader = useCallback((anyway = false) => {
    if (state.readerChosen && !anyway) return false;
    setState(prev => ({ ...prev, currentStep: 'apiConfig', afterSetup: 'processing' }));
    return true;
  }, [state.readerChosen]);

  const requestRun = useCallback((runRequested: boolean) => {
    setState(prev => ({ ...prev, runRequested }));
  }, []);

  const setBenchmark = useCallback((benchmark: BenchmarkResult) => {
    setState(prev => ({ ...prev, benchmark }));
  }, []);

  const addCoaching = useCallback((found: CoachingSet) => {
    setState(prev => ({ ...prev, coaching: new Map(prev.coaching).set(found.documentId, found) }));
  }, []);

  const setTeamManager = useCallback((teamManager: string) => {
    setState(prev => ({ ...prev, teamManager }));
  }, []);

  const setCurrentStep = useCallback((step: AnalysisStep) => {
    setState(prev => ({ ...prev, currentStep: step }));
  }, []);

  const selectDocument = useCallback((docId: string | null) => {
    setState(prev => ({ ...prev, selectedDocumentId: docId }));
  }, []);

  const calculateTier = useCallback((alignmentScore: number, qualityScore: number) => {
    const composite = (alignmentScore * 0.6) + (qualityScore * 0.4);
    if (composite >= 80) {
      return { tier: 'high' as const, color: '#0D9488', label: 'Strong Strategic Fit', composite };
    }
    if (composite >= 50) {
      return { tier: 'moderate' as const, color: '#F59E0B', label: 'Partial Alignment', composite };
    }
    return { tier: 'low' as const, color: '#E11D48', label: 'Requires Revision', composite };
  }, []);

  const value: AnalysisContextType = {
    ...state,
    setReader,
    addStrategyDocument,
    setGoalDocuments,
    removeDocument,
    restore,
    needReader,
    requestRun,
    setBenchmark,
    addCoaching,
    setTeamManager,
    setCurrentStep,
    selectDocument,
    calculateTier,
  };

  return (
    <AnalysisContext.Provider value={value}>
      {children}
    </AnalysisContext.Provider>
  );
}

export function useAnalysis() {
  const context = useContext(AnalysisContext);
  if (context === undefined) {
    throw new Error('useAnalysis must be used within an AnalysisProvider');
  }
  return context;
}
