export type ResearchStatusType = {
  step: string;
  message: string;
};

export type ResearchOutput = {
  summary: string;
  details: {
    report: string;
  };
};

export type ReportType = 'standard' | 'acquisition';

export type ResearchCategory = 'company' | 'industry' | 'financial' | 'news' | 'acquisition';

// Partial because the acquisition category only exists for acquisition reports
export type EnrichmentCounts = Partial<Record<ResearchCategory, { total: number; enriched: number }>>;

export type BriefingStatus = Partial<Record<ResearchCategory, boolean>>;

export const categoriesFor = (reportType: ReportType): ResearchCategory[] =>
  reportType === 'acquisition'
    ? ['company', 'industry', 'financial', 'acquisition', 'news']
    : ['company', 'industry', 'financial', 'news'];

export type GlassStyle = {
  base: string;
  card: string;
  input: string;
};

export type AnimationStyle = {
  fadeIn: string;
  writing: string;
};

export type ResearchStatusProps = {
  status: ResearchStatusType | null;
  error: string | null;
  isComplete: boolean;
  currentPhase: 'search' | 'enrichment' | 'briefing' | 'complete' | null;
  isResetting: boolean;
  glassStyle: GlassStyle;
  loaderColor: string;
  statusRef: React.RefObject<HTMLDivElement>;
};

export type ResearchQueriesProps = {
  categories: ResearchCategory[];
  queries: Array<{
    text: string;
    number: number;
    category: string;
  }>;
  streamingQueries: {
    [key: string]: {
      text: string;
      number: number;
      category: string;
      isComplete: boolean;
    };
  };
  isExpanded: boolean;
  onToggleExpand: () => void;
  isResetting: boolean;
  glassStyle: string;
}; 