import type { VerificationStatus } from './dashboard';

export interface QueryRequest {
  question: string;
}

export type SpecialistAgentId = 'risk' | 'infrastructure' | 'budget' | 'policy' | 'mitigation';

export interface SpecialistAnalysis {
  id: SpecialistAgentId;
  status: 'processing' | 'completed' | 'unavailable';
  summary?: string;
  keyFindings?: string[];
  riskFactors?: string[];
  constraints?: string[];
  evidenceSources?: SpecialistEvidenceSource[];
  relatedEntities?: SpecialistRelatedEntity[];
}

export interface SpecialistEvidenceSource {
  id: string;
  title: string;
  documentType?: string;
  relevantPages?: string;
  section?: string;
  status?: VerificationStatus;
}

export interface SpecialistRelatedEntity {
  id: string;
  label: string;
  type: string;
  relationship?: string;
}

export interface QuerySummary {
  id: string;
  question: string;
  status: VerificationStatus;
  submittedAt: string;
  synthesis?: string;
  recommendation?: string;
  specialistInputCount?: number;
  confidenceScore?: number;
  processingTimeSeconds?: number;
  specialistAnalyses?: SpecialistAnalysis[];
}

export interface QuerySubmissionResponse {
  queryId: string;
  status: 'submitted' | 'processing' | 'completed';
}
