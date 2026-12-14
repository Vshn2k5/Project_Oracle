/**
 * Exact TypeScript contracts matching the live Stage 8 / 8.1 FastAPI OpenAPI schema
 * under VITE_API_BASE_URL (http://127.0.0.1:8000/api/v1).
 */

export interface BackendHealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface BackendReadyResponse {
  ready: boolean;
  database_connected: boolean;
  database: string;
  uri_scheme: string;
  vector_index_present?: boolean | null;
  vector_index_state?: string | null;
  fulltext_index_present?: boolean | null;
  embedding_ready: boolean;
  entity_catalog_size: number;
  latency_ms: number;
  failure_category?: string | null;
  message: string;
}

export interface BackendComponentStatusItem {
  status: string;
  details: string;
  required_for_retrieval: boolean;
}

export interface BackendSystemStatusResponse {
  api_status: string;
  database: BackendReadyResponse;
  components: Record<string, BackendComponentStatusItem>;
  future_endpoints_not_implemented: string[];
}

export interface BackendDocumentItem {
  id: string;
  title?: string | null;
  source?: string | null;
  document_type?: string | null;
  publication_date?: string | null;
  chunk_count: number;
}

export interface BackendDocumentListResponse {
  count: number;
  documents: BackendDocumentItem[];
}

export interface BackendDocumentDetailResponse extends BackendDocumentItem {
  entities_count: number;
  claims_count: number;
  evidence_count: number;
  relationships_count: number;
  coverage_preview?: {
    total_pages?: number | null;
    total_pdf_chunks?: number | null;
    ingested_chunks?: number | null;
    human_approved_for_ingestion?: boolean;
    policy?: string | null;
  } | null;
}

export interface BackendDocumentChunksResponse {
  document: BackendDocumentItem;
  chunk_count: number;
  chunks: Array<{
    id: string;
    page: number;
    chunk_index: number;
    text: string;
    source_path?: string | null;
    entities: Array<{ id: string; name?: string | null; labels?: string[] }>;
    claims: Array<{ id: string; statement?: string | null; confidence?: number }>;
    evidence: Array<{
      id: string;
      text?: string | null;
      claim_id?: string | null;
      supports?: boolean | null;
      evidence_span?: [number, number] | null;
    }>;
  }>;
  coverage_preview?: BackendDocumentDetailResponse['coverage_preview'];
  limitations: string[];
}

export interface BackendDashboardSummaryResponse {
  documents_count: number;
  chunks_count: number;
  domain_entities_count: number;
  claims_count: number;
  evidence_count: number;
  domain_relationships_count: number;
  total_nodes_count: number;
  total_relationships_count: number;
  entity_types_count: number;
  relationship_types_count: number;
  latest_document?: BackendDocumentItem | null;
  coverage_preview?: BackendDocumentDetailResponse['coverage_preview'];
  analyses_available: boolean;
  recent_analyses_count?: number | null;
  flood_risk_map_available: boolean;
  limitations: string[];
}

export interface BackendGraphNodeRaw {
  id: string;
  labels?: string[];
  properties?: Record<string, unknown>;
}

export interface BackendGraphEdgeRaw {
  id?: string;
  source_id: string;
  relationship_type: string;
  target_id: string;
  properties?: Record<string, unknown>;
}

export interface BackendGraphSnapshotResponse {
  limit: number;
  node_count: number;
  edge_count: number;
  bounded: boolean;
  nodes: BackendGraphNodeRaw[];
  edges: BackendGraphEdgeRaw[];
}

export interface BackendGraphSummaryResponse {
  entities: number;
  relationships: number;
  total_nodes: number;
  total_relationships: number;
  documents: number;
  chunks: number;
  claims: number;
  evidence: number;
  entity_types: number;
  relationship_types: number;
  domain_entity_labels: string[];
  relationship_type_names: string[];
  bounded: boolean;
}

export interface BackendGraphSearchResponse {
  query: string;
  count: number;
  bounded_limit: number;
  results: Array<{
    id: string;
    label: string;
    type: string;
    labels: string[];
    score: number;
  }>;
}

export interface BackendGraphEntityDetailResponse {
  id: string;
  name: string;
  type: string;
  labels: string[];
  description?: string | null;
  properties: Record<string, unknown>;
  relationships: Array<{
    relationship_id: string;
    type: string;
    direction: 'outgoing' | 'incoming';
    entity_id: string;
    entity_label: string;
    entity_type: string;
  }>;
  evidence: Array<{
    id: string;
    claim: string;
    document_id: string;
    document_title: string;
    page?: number | null;
  }>;
  source_documents: Array<{
    id: string;
    title: string;
    type?: string | null;
    pages?: number[];
  }>;
}

export interface BackendRetrievedChunkDTO {
  chunk_id: string;
  text: string;
  page_number: number;
  document_id: string;
  source_path: string;
  source_title?: string | null;
  source_origin?: string | null;
  review_status?: string | null;
  entity_ids: string[];
  vector_score_raw: number;
  keyword_score_raw: number;
  graph_score_raw: number;
  vector_score_normalized: number;
  keyword_score_normalized: number;
  graph_score_normalized: number;
  final_score: number;
  retrieval_sources: string[];
}

export interface BackendSearchRequest {
  query: string;
  top_k?: number;
  vector_threshold?: number;
  keyword_threshold?: number;
  refresh_entity_catalog?: boolean;
}

export type BackendCoverageStatus =
  | 'empty_query'
  | 'unavailable_database'
  | 'degraded_no_candidates'
  | 'no_relevant_candidates'
  | 'conflicting_evidence'
  | 'uncertain_applicability'
  | 'adequate_with_qualifications'
  | 'adequate'
  | 'partial'
  | 'scope_mismatch'
  | 'insufficient'
  | string;

export type BackendRetrievalExecutionStatus =
  | 'completed'
  | 'degraded'
  | 'failed'
  | 'rejected_empty'
  | string;

export type BackendConclusionReadiness =
  | 'ready_for_synthesis'
  | 'qualified_for_synthesis'
  | 'conflict_unresolved_do_not_conclude'
  | 'service_degraded_do_not_conclude'
  | 'insufficient_do_not_conclude'
  | string;

export interface BackendEvidenceRoleEntry {
  record_type: 'evidence' | 'chunk';
  role: 'supporting' | 'background_only';
  covered_dimensions: string[];
  partial_dimensions: string[];
  mismatched_or_unestablished_dimensions: string[];
}

export interface BackendRequirementAssessment {
  dimension: string;
  requirement: string;
  mandatory: boolean;
  status: string;
  reason: string;
  supporting_evidence_ids: string[];
  supporting_chunk_ids: string[];
  background_evidence_ids?: string[];
  background_chunk_ids?: string[];
}

export interface BackendEvidenceCoverage {
  contract_version?: string;
  coverage_status?: BackendCoverageStatus;
  recommended_retrieval_status?: string;
  retrieval_execution_status?: BackendRetrievalExecutionStatus;
  conclusion_readiness?: BackendConclusionReadiness;
  global_applicability_semantics?: string;
  evidence_basis?: string;
  applicability_summary?: string;
  requirement_assessments?: BackendRequirementAssessment[];
  applicable_evidence_ids?: string[];
  applicable_chunk_ids?: string[];
  background_evidence_ids?: string[];
  background_chunk_ids?: string[];
  evidence_role_map?: Record<string, BackendEvidenceRoleEntry>;
  missing_requirements?: string[];
  potential_conflict_detected?: boolean;
  ambiguity_preserved?: boolean;
  component_degraded?: boolean;
  diagnostic_reasons?: string[];
  epistemic_limitations?: string[];
}

export interface BackendSearchResponse {
  request_id: string;
  query: string;
  retrieval_status:
    | 'success'
    | 'no_relevant_context'
    | 'insufficient_evidence'
    | 'retrieval_component_unavailable'
    | 'database_unavailable'
    | string;
  score_calibration: string;
  scoring_metadata?: Record<string, unknown>;
  evidence_coverage?: BackendEvidenceCoverage | null;
  chunks: BackendRetrievedChunkDTO[];
  matched_entities: Array<Record<string, unknown>>;
  ambiguous_entities: Array<Record<string, unknown>>;
  entities: Array<Record<string, unknown>>;
  relationships: Array<Record<string, unknown>>;
  claims: Array<Record<string, unknown>>;
  evidence: Array<Record<string, unknown>>;
  sources: Array<Record<string, unknown>>;
  component_latencies_ms: Record<string, number>;
  component_statuses: Record<string, string>;
  warnings: string[];
  limitations: string[];
}

export interface BackendEvidenceDetailResponse {
  evidence_id: string;
  evidence_quote?: string | null;
  evidence_span?: [number, number] | null;
  supports?: boolean | null;
  claim_id?: string | null;
  claim_statement?: string | null;
  claim_confidence?: number | null;
  subject_entity_id?: string | null;
  subject_entity_name?: string | null;
  subject_entity_labels: string[];
  chunk_id?: string | null;
  chunk_preview?: string | null;
  page_number?: number | null;
  source_path?: string | null;
  document_id?: string | null;
  source_title?: string | null;
  source_origin?: string | null;
}
