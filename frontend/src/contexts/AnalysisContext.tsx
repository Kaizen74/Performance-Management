import { createContext, useContext, useState, useCallback, ReactNode } from 'react';

// Types
export interface ProcessedDocument {
  documentId: string;
  fileName: string;
  documentType: 'strategy' | 'goals';
  extractedText: string;
  structuredSections: Array<{
    heading: string;
    content: string;
    hierarchy: number;
  }>;
  metadata: {
    pageCount: number;
    wordCount: number;
    extractionTimestamp: string;
  };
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

export interface GoalRecommendation {
  recommendationId: string;
  goalId: string;
  originalGoal: string;
  originalClassification: Quadrant;
  gaps: string[];
  suggestedWording: string;
  questions: string[];
  links: Array<{ itemId: string; itemText: string }>;
  rationale: string;
}

export interface RecommendationSet {
  documentId: string;
  recommendations: GoalRecommendation[];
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

export type AnalysisStep =
  | 'apiConfig'
  | 'uploadStrategy'
  | 'uploadGoals'
  | 'processing'
  | 'framework'
  | 'portfolioRecommendations'
  | 'dashboard'
  | 'documentDetail'
  | 'recommendations'
  | 'benchmark'
  | 'export';

interface AnalysisState {
  /** Empty means the built-in checker. Kept in memory only, so it is gone when the tab closes. */
  apiKey: string;
  /** The Claude model that reads the goals. Null with the built-in checker. */
  model: ClaudeModel | null;
  strategyDocuments: ProcessedDocument[];
  goalDocuments: ProcessedDocument[];
  strategicFramework: StrategicFramework | null;
  goalAnalyses: GoalAnalysis[];
  /** People whose goals could not be analysed, and why */
  failedAnalyses: GoalAnalysis[];
  benchmark: BenchmarkResult | null;
  recommendations: Map<string, RecommendationSet>;
  currentStep: AnalysisStep;
  selectedDocumentId: string | null;
  isProcessing: boolean;
  processingStep: string;
  error: string | null;
}

interface AnalysisContextType extends AnalysisState {
  setReader: (apiKey: string, model: ClaudeModel | null) => void;
  addStrategyDocument: (doc: ProcessedDocument) => void;
  addGoalDocument: (doc: ProcessedDocument) => void;
  removeDocument: (docId: string, type: 'strategy' | 'goals') => void;
  setStrategicFramework: (framework: StrategicFramework) => void;
  /** Replaces the previous run, so nobody is counted twice */
  setGoalAnalyses: (analyses: GoalAnalysis[]) => void;
  setBenchmark: (result: BenchmarkResult) => void;
  addRecommendations: (docId: string, recs: RecommendationSet) => void;
  setCurrentStep: (step: AnalysisStep) => void;
  selectDocument: (docId: string | null) => void;
  setProcessing: (isProcessing: boolean, step?: string) => void;
  setError: (error: string | null) => void;
  clearAll: () => void;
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
  strategyDocuments: [],
  goalDocuments: [],
  strategicFramework: null,
  goalAnalyses: [],
  failedAnalyses: [],
  benchmark: null,
  recommendations: new Map(),
  currentStep: 'apiConfig',
  selectedDocumentId: null,
  isProcessing: false,
  processingStep: '',
  error: null,
};

const AnalysisContext = createContext<AnalysisContextType | undefined>(undefined);

export function AnalysisProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AnalysisState>(initialState);

  const setReader = useCallback((apiKey: string, model: ClaudeModel | null) => {
    setState(prev => ({ ...prev, apiKey, model }));
  }, []);

  const addStrategyDocument = useCallback((doc: ProcessedDocument) => {
    setState(prev => ({
      ...prev,
      strategyDocuments: [...prev.strategyDocuments, doc],
    }));
  }, []);

  const addGoalDocument = useCallback((doc: ProcessedDocument) => {
    setState(prev => ({
      ...prev,
      goalDocuments: [...prev.goalDocuments, doc],
    }));
  }, []);

  const removeDocument = useCallback((docId: string, type: 'strategy' | 'goals') => {
    setState(prev => ({
      ...prev,
      [type === 'strategy' ? 'strategyDocuments' : 'goalDocuments']:
        prev[type === 'strategy' ? 'strategyDocuments' : 'goalDocuments']
          .filter(d => d.documentId !== docId),
    }));
  }, []);

  const setStrategicFramework = useCallback((framework: StrategicFramework) => {
    setState(prev => ({ ...prev, strategicFramework: framework }));
  }, []);

  const setGoalAnalyses = useCallback((analyses: GoalAnalysis[]) => {
    setState(prev => ({
      ...prev,
      goalAnalyses: analyses.filter(a => !a.error),
      failedAnalyses: analyses.filter(a => a.error),
      benchmark: null,
      recommendations: new Map(),
      selectedDocumentId: null,
    }));
  }, []);

  const setBenchmark = useCallback((benchmark: BenchmarkResult) => {
    setState(prev => ({ ...prev, benchmark }));
  }, []);

  const addRecommendations = useCallback((docId: string, recs: RecommendationSet) => {
    setState(prev => {
      const newRecs = new Map(prev.recommendations);
      newRecs.set(docId, recs);
      return { ...prev, recommendations: newRecs };
    });
  }, []);

  const setCurrentStep = useCallback((step: AnalysisStep) => {
    setState(prev => ({ ...prev, currentStep: step }));
  }, []);

  const selectDocument = useCallback((docId: string | null) => {
    setState(prev => ({ ...prev, selectedDocumentId: docId }));
  }, []);

  const setProcessing = useCallback((isProcessing: boolean, step = '') => {
    setState(prev => ({ ...prev, isProcessing, processingStep: step }));
  }, []);

  const setError = useCallback((error: string | null) => {
    setState(prev => ({ ...prev, error }));
  }, []);

  const clearAll = useCallback(() => {
    setState(prev => ({ ...initialState, apiKey: prev.apiKey, model: prev.model }));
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
    addGoalDocument,
    removeDocument,
    setStrategicFramework,
    setGoalAnalyses,
    setBenchmark,
    addRecommendations,
    setCurrentStep,
    selectDocument,
    setProcessing,
    setError,
    clearAll,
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
