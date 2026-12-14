import type { GraphDomainEntityType } from './graph';

export type DocumentCategory = 'Risk' | 'Infrastructure' | 'Budget' | 'Policy' | 'Mitigation' | 'Other';
export type LegacyPreviewEntityCategory = 'Location' | 'Agency' | 'Metric';
export type DocumentEntityCategory = GraphDomainEntityType | LegacyPreviewEntityCategory;
export type DocumentStatus = 'uploaded' | 'processing' | 'partially_processed' | 'indexed' | 'verified' | 'failed';
export type ExtractionMethod = 'pdf_text' | 'ocr' | 'other';
export type ProcessingStageStatus = 'completed' | 'current' | 'pending' | 'failed' | 'skipped';

export const documentCategories: DocumentCategory[] = [
  'Risk',
  'Infrastructure',
  'Budget',
  'Policy',
  'Mitigation',
  'Other',
];

export interface PipelineStageInfo {
  name: string;
  label: string;
  status: ProcessingStageStatus;
  error?: string;
  timestamp?: string;
}

export interface DocumentFailureDetails {
  failedStage: string;
  failedStageName: string;
  errorCode: string;
  reason: string;
  message: string;
  retryable: boolean;
  userActions: string[];
  suggestedFix?: string;
}

export interface ProcessingPipelineStages {
  ocr: ProcessingStageStatus;
  chunking: ProcessingStageStatus;
  entityExtraction: ProcessingStageStatus;
  graphConstruction: ProcessingStageStatus;
  vectorIndexing: ProcessingStageStatus;
}

export interface DocumentChunk {
  id: string;
  page: number;
  chunkIndex: number;
  content: string;
  tokenCount?: number;
  sourcePath?: string;
  extractedEntities: string[];
  claims?: Array<{ id: string; statement: string; confidence?: number }>;
  evidence?: Array<{ id: string; text: string; claimId?: string; supports?: boolean; evidenceSpan?: [number, number] | null }>;
  relevanceScore?: number;
}

export interface DocumentCoveragePreview {
  total_pages?: number | null;
  total_pdf_chunks?: number | null;
  ingested_chunks?: number | null;
  human_approved_for_ingestion?: boolean;
  policy?: string | null;
}

export interface OracleDocument {
  id: string;
  title: string;
  type: string;
  category: DocumentCategory;
  source: string;
  year: number | null;
  pages: number | null;
  status: DocumentStatus;
  indexed?: boolean;
  isLiveBackend?: boolean;
  fileUrl?: string;
  fileName?: string;
  fileSize?: string;
  uploadedAt?: string;
  publicationDate?: string | null;
  department?: string;
  summary?: string;
  chunksCount?: number;
  entitiesCount?: number;
  claimsCount?: number;
  evidenceCount?: number;
  relationshipsCount?: number;
  coveragePreview?: DocumentCoveragePreview | null;
  tags?: string[];
  failureDetails?: DocumentFailureDetails;
  stages?: PipelineStageInfo[];
  processingStages?: ProcessingPipelineStages;
  processing?: Record<string, ProcessingStageStatus>;
}

export interface DocumentMetadataUpdate {
  title: string;
  type: string;
  category: DocumentCategory;
  source: string;
  year: number;
  department?: string;
  tags?: string[];
  summary?: string;
}

export interface DocumentPageContent {
  page: number;
  text: string;
  extractionMethod: ExtractionMethod;
  contentType?: string;
  chunks?: DocumentChunk[];
}

export interface DocumentEntity {
  id: string;
  name: string;
  type: string;
  pages: number[];
  confidence?: number;
  category?: DocumentEntityCategory;
}

export interface DocumentRelationship {
  sourceEntity: string;
  relationship: string;
  targetEntity: string;
  page: number;
}

export interface DocumentAnalysisUsage {
  id: string;
  title: string;
  status: 'verified' | 'partially_verified' | 'conflicting_evidence' | 'insufficient_evidence';
  evidenceReferences: number;
}

export interface DocumentTrace {
  document?: string;
  evidence?: Array<{ label: string; page?: number; text?: string }>;
  claims?: Array<{ label: string; evidenceId?: string }>;
  entities?: Array<{ label: string; entityId?: string }>;
  analyses?: Array<{ label: string; analysisId?: string }>;
}

export interface DocumentListResponse {
  count?: number;
  documents: OracleDocument[];
}

export interface DocumentPageResponse {
  pages: DocumentPageContent[];
}

export interface DocumentProcessingStatusResponse {
  documentId: string;
  status: DocumentStatus;
  failedStage?: string;
  errorCode?: string;
  message?: string;
  retryable?: boolean;
  failureDetails?: DocumentFailureDetails;
  stages?: PipelineStageInfo[];
  processing?: Record<string, ProcessingStageStatus>;
  processingStages?: ProcessingPipelineStages;
}

export interface DocumentEntitiesResponse {
  entities: DocumentEntity[];
}

export interface DocumentRelationshipsResponse {
  relationships: DocumentRelationship[];
}

export interface DocumentChunksResponse {
  chunks: DocumentChunk[];
  limitations?: string[];
  coveragePreview?: DocumentCoveragePreview | null;
}

export interface DocumentAnalysesResponse {
  analyses: DocumentAnalysisUsage[];
}

export interface DocumentTraceResponse {
  trace: DocumentTrace;
}
