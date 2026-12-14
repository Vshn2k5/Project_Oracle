export type VerificationStatus =
  | 'verified'
  | 'partially_verified'
  | 'conflicting_evidence'
  | 'insufficient_evidence';

export interface DashboardMetric {
  title: string;
  value?: number | null;
  trend?: string;
  trendLabel?: string;
}

export interface RecentAnalysis {
  id: string;
  question: string;
  date: string;
  status: VerificationStatus;
  evidenceCount: number;
}

export interface DashboardActivity {
  id: string;
  label: string;
  detail: string;
  occurredAt: string;
}

export interface KnowledgeBaseSummary {
  documentsProcessed: number;
  documentsTotal: number;
  evidenceVerified?: number | null;
  evidenceTotal: number;
  graphEntities: number;
  graphRelationships: number;
  totalNodes?: number;
  totalRelationships?: number;
  chunksIndexed?: number;
  claimsCount?: number;
  lastSync: string;
}

export type ServiceState = 'operational' | 'degraded' | 'unavailable' | 'processing';

export interface SystemStatus {
  documentProcessing: ServiceState;
  knowledgeGraph: ServiceState;
  retrievalServices: ServiceState;
  aiAgents: ServiceState;
  verificationEngine: ServiceState;
}

export interface DashboardOverview {
  metrics: {
    documentsIndexed: number;
    graphEntities: number;
    evidenceSources: number;
    recentAnalyses: number | null;
  };
  recentAnalyses: RecentAnalysis[];
  recentActivity?: DashboardActivity[];
  knowledgeBase: KnowledgeBaseSummary;
  systemStatus: SystemStatus;
  analysesAvailable?: boolean;
  floodRiskMapAvailable?: boolean;
  coverageSummary?: {
    totalPdfChunks: number;
    ingestedChunks: number;
    totalPages: number;
    humanApprovedForExpansion: boolean;
  } | null;
  limitations?: string[];
  floodRisk?: {
    mapImageUrl: string;
    description?: string;
  };
}
