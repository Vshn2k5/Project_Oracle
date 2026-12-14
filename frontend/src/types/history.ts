/* ──────────────────────────────────────────────────────────────────────────────
 *  Analysis History Domain Types for Project Oracle
 * ────────────────────────────────────────────────────────────────────────────── */

export type AnalysisStatus =
  | 'verified'
  | 'partially_verified'
  | 'conflicting'
  | 'insufficient'
  | 'failed';

export type AnalysisCategory =
  | 'Flood Risk'
  | 'Infrastructure'
  | 'Budget & Finance'
  | 'Policy & Compliance'
  | 'Mitigation & Preparedness';

export interface AnalysisSummaryStats {
  total: number;
  verified: number;
  partiallyVerified: number;
  needsReview: number;
  failed: number;
}

export interface AnalysisItemSummary {
  id: string;
  /** Short, user-friendly display label (e.g. "#ORA-001") */
  displayId: string;
  question: string;
  category: AnalysisCategory;
  timestamp: string;
  status: AnalysisStatus;
  evidenceCount: number;
  verifiedByCount: number;
  summaryText: string;
}

export interface AgentFinding {
  agentId: string;
  agentName: string;
  role: string;
  summaryFinding: string;
  keyFactors: string[];
  constraints: string[];
  evidenceCount: number;
  sourceDocuments: {
    id: string;
    title: string;
    pages: number[];
  }[];
}

export interface EvidenceItem {
  id: string;
  documentId: string;
  documentTitle: string;
  documentType: string;
  page: number;
  quote: string;
  status: 'VERIFIED' | 'UNVERIFIED' | 'CONFLICTING';
  confidenceScore: number;
}

export interface GraphContextEntity {
  id: string;
  label: string;
  type: string;
}

export interface GraphContextRel {
  id: string;
  sourceId: string;
  targetId: string;
  label: string;
}

export interface GraphContextData {
  entities: GraphContextEntity[];
  relationships: GraphContextRel[];
}

export interface SourceTraceNode {
  id: string;
  level: 'recommendation' | 'agent' | 'claim' | 'evidence' | 'document';
  title: string;
  detail: string;
  documentId?: string;
  page?: number;
  children?: SourceTraceNode[];
}

export interface VerificationCheck {
  id: string;
  name: string;
  status: 'passed' | 'warning' | 'failed';
  detail: string;
}

export interface AnalysisRecordDetail {
  id: string;
  /** Short, user-friendly display label (e.g. "#ORA-001") */
  displayId: string;
  question: string;
  category: AnalysisCategory;
  timestamp: string;
  status: AnalysisStatus;
  evidenceCount: number;
  recommendation: {
    title: string;
    text: string;
    supportingFactors: string[];
    constraints: string[];
    alternativesConsidered: string[];
    limitations: string[];
  };
  decisionSynthesis: {
    summary: string;
    agentContributions: {
      agentName: string;
      role: string;
      keyInsight: string;
    }[];
  };
  agentFindings: AgentFinding[];
  evidenceItems: EvidenceItem[];
  graphContext: GraphContextData;
  sourceTrace: SourceTraceNode[];
  verificationStatus: {
    overallStatus: AnalysisStatus;
    summaryText: string;
    checks: VerificationCheck[];
  };
  pipelineStatus: {
    created: string;
    retrieved: string;
    analyzed: string;
    verified: string;
    completed: string;
  };
}
