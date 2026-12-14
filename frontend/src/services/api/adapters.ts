import type { DashboardOverview, ServiceState } from '../../types/dashboard';
import type {
  DocumentChunk,
  DocumentChunksResponse,
  DocumentEntitiesResponse,
  DocumentRelationshipsResponse,
  DocumentTraceResponse,
  OracleDocument,
} from '../../types/documents';
import {
  GRAPH_ENTITY_TYPES,
  type GraphEntity,
  type GraphEntityDetails,
  type GraphOverview,
  type GraphRelationship,
  type GraphSearchResult,
  type GraphSummary,
} from '../../types/graph';
import type {
  BackendDashboardSummaryResponse,
  BackendDocumentChunksResponse,
  BackendDocumentDetailResponse,
  BackendDocumentItem,
  BackendEvidenceDetailResponse,
  BackendGraphEntityDetailResponse,
  BackendGraphSearchResponse,
  BackendGraphSnapshotResponse,
  BackendGraphSummaryResponse,
  BackendSearchResponse,
  BackendSystemStatusResponse,
} from '../../types/oracleApi';
import type { OracleSystemStatus, ServiceHealth } from '../../types/settings';

const PREFERRED_LABELS: readonly string[] = GRAPH_ENTITY_TYPES;

function pickPrimaryLabel(labels?: string[]): string {
  if (!Array.isArray(labels) || labels.length === 0) return 'Unknown';
  for (const preferred of PREFERRED_LABELS) {
    if (labels.includes(preferred)) return preferred;
  }
  return String(labels[0]);
}

function asString(value: unknown): string | undefined {
  return typeof value === 'string' && value.trim() ? value.trim() : undefined;
}

function mapComponentToServiceState(raw?: string): ServiceState {
  if (raw === 'online' || raw === 'ok' || raw === 'operational') return 'operational';
  if (raw === 'degraded' || raw === 'frozen_unavailable_not_required') return 'unavailable';
  return 'unavailable';
}

function mapHealthToSettingsState(raw?: string): ServiceHealth {
  if (raw === 'ok' || raw === 'online' || raw === 'operational') return 'operational';
  if (raw === 'degraded') return 'degraded';
  return 'unavailable';
}

export function adaptSystemStatus(
  sys: BackendSystemStatusResponse,
  healthVersion = '0.8.0',
): OracleSystemStatus {
  const mappedComponents: NonNullable<OracleSystemStatus['components']> = {};
  for (const [key, val] of Object.entries(sys.components ?? {})) {
    mappedComponents[key] = {
      status: val.status,
      details: val.details,
      requiredForRetrieval: Boolean(val.required_for_retrieval),
    };
  }

  return {
    version: `v${healthVersion}`,
    environment: 'development',
    overallStatus: mapHealthToSettingsState(sys.api_status),
    backend: 'operational',
    knowledgeBase: sys.database?.ready ? 'operational' : 'unavailable',
    databaseName: sys.database?.database,
    uriScheme: sys.database?.uri_scheme,
    vectorIndexState: sys.database?.vector_index_state ?? null,
    fulltextIndexPresent: sys.database?.fulltext_index_present ?? null,
    embeddingReady: Boolean(sys.database?.embedding_ready),
    entityCatalogSize: Number(sys.database?.entity_catalog_size ?? 0),
    latencyMs: Number(sys.database?.latency_ms ?? 0),
    components: mappedComponents,
    futureEndpointsNotImplemented: sys.future_endpoints_not_implemented ?? [],
  };
}

export function adaptDashboardOverview(
  summary: BackendDashboardSummaryResponse,
  system: BackendSystemStatusResponse,
): DashboardOverview {
  const dbReady = Boolean(system.database?.ready);
  const retrievalOnline = system.components?.hybrid_retrieval?.status === 'online';
  const embOnline = Boolean(system.database?.embedding_ready);

  const preview = summary.coverage_preview;
  const coverageSummary =
    preview && preview.total_pdf_chunks
      ? {
          totalPdfChunks: Number(preview.total_pdf_chunks),
          ingestedChunks: Number(preview.ingested_chunks ?? summary.chunks_count),
          totalPages: Number(preview.total_pages ?? 0),
          humanApprovedForExpansion: Boolean(preview.human_approved_for_ingestion),
        }
      : null;

  return {
    metrics: {
      documentsIndexed: summary.documents_count,
      graphEntities: summary.domain_entities_count,
      evidenceSources: summary.evidence_count,
      recentAnalyses: summary.analyses_available ? (summary.recent_analyses_count ?? 0) : null,
    },
    recentAnalyses: [],
    recentActivity: summary.latest_document
      ? [
          {
            id: `doc-${summary.latest_document.id}`,
            label: `${summary.latest_document.title || summary.latest_document.id} indexed`,
            detail: `${summary.latest_document.chunk_count} chunk(s) persisted in AuraDB (${summary.domain_entities_count} entities, ${summary.evidence_count} evidence records)`,
            occurredAt: summary.latest_document.publication_date || 'Persisted in AuraDB',
          },
        ]
      : [],
    knowledgeBase: {
      documentsProcessed: summary.documents_count,
      documentsTotal: summary.documents_count,
      evidenceVerified: null, // Semantic verification pending LLM / expert review
      evidenceTotal: summary.evidence_count,
      graphEntities: summary.domain_entities_count,
      graphRelationships: summary.domain_relationships_count,
      totalNodes: summary.total_nodes_count,
      totalRelationships: summary.total_relationships_count,
      chunksIndexed: summary.chunks_count,
      claimsCount: summary.claims_count,
      lastSync: `AuraDB ${system.database?.database || 'Knowledge Graph'} (${dbReady ? 'ONLINE' : 'UNAVAILABLE'})`,
    },
    systemStatus: {
      documentProcessing: dbReady && embOnline ? 'operational' : 'unavailable',
      knowledgeGraph: dbReady ? 'operational' : 'unavailable',
      retrievalServices: retrievalOnline ? 'operational' : 'degraded',
      aiAgents: mapComponentToServiceState(system.components?.llm_inference?.status),
      verificationEngine: 'unavailable',
    },
    analysesAvailable: Boolean(summary.analyses_available),
    floodRiskMapAvailable: Boolean(summary.flood_risk_map_available),
    coverageSummary,
    limitations: summary.limitations ?? [],
  };
}

export function adaptDocumentItem(
  item: BackendDocumentItem | BackendDocumentDetailResponse,
): OracleDocument {
  const detail = item as Partial<BackendDocumentDetailResponse>;
  const pubDate = item.publication_date ?? null;
  let parsedYear: number | null = null;
  if (pubDate) {
    const match = /\b(19|20)\d{2}\b/.exec(pubDate);
    if (match) parsedYear = Number(match[0]);
  }
  const sourcePath = item.source || 'Unknown source';
  const fileName = sourcePath.includes('/') ? sourcePath.split('/').pop() : sourcePath;

  return {
    id: item.id,
    title: item.title || item.id,
    type: item.document_type || 'Unknown type',
    category: 'Other',
    source: sourcePath,
    year: parsedYear,
    pages: detail.coverage_preview?.total_pages ?? null,
    status: item.chunk_count > 0 ? 'partially_processed' : 'uploaded',
    indexed: item.chunk_count > 0,
    isLiveBackend: true,
    fileName,
    publicationDate: pubDate,
    chunksCount: item.chunk_count,
    entitiesCount: typeof detail.entities_count === 'number' ? detail.entities_count : undefined,
    claimsCount: typeof detail.claims_count === 'number' ? detail.claims_count : undefined,
    evidenceCount: typeof detail.evidence_count === 'number' ? detail.evidence_count : undefined,
    relationshipsCount:
      typeof detail.relationships_count === 'number' ? detail.relationships_count : undefined,
    coveragePreview: detail.coverage_preview ?? null,
  };
}

export function adaptDocumentChunks(payload: BackendDocumentChunksResponse): {
  chunks: DocumentChunksResponse;
  entities: DocumentEntitiesResponse;
  relationships: DocumentRelationshipsResponse;
  trace: DocumentTraceResponse;
} {
  const entityPageMap = new Map<string, { id: string; name: string; type: string; pages: Set<number> }>();
  const evidenceTrace: Array<{ label: string; page?: number; text?: string }> = [];
  const claimTrace: Array<{ label: string; evidenceId?: string }> = [];

  const adaptedChunks: DocumentChunk[] = payload.chunks.map((chunk) => {
    const entityNames: string[] = [];
    for (const ent of chunk.entities ?? []) {
      const name = ent.name || ent.id;
      entityNames.push(name);
      const entType = pickPrimaryLabel(ent.labels);
      const existing = entityPageMap.get(ent.id);
      if (existing) {
        existing.pages.add(chunk.page);
      } else {
        entityPageMap.set(ent.id, {
          id: ent.id,
          name,
          type: entType,
          pages: new Set([chunk.page]),
        });
      }
    }

    for (const cl of chunk.claims ?? []) {
      claimTrace.push({
        label: cl.statement || cl.id,
      });
    }
    for (const ev of chunk.evidence ?? []) {
      evidenceTrace.push({
        label: ev.id,
        page: chunk.page,
        text: ev.text || undefined,
      });
    }

    return {
      id: chunk.id,
      page: chunk.page,
      chunkIndex: chunk.chunk_index,
      content: chunk.text,
      sourcePath: chunk.source_path ?? undefined,
      extractedEntities: entityNames,
      claims: (chunk.claims ?? []).map((cl) => ({
        id: cl.id,
        statement: cl.statement || cl.id,
        confidence: cl.confidence,
      })),
      evidence: (chunk.evidence ?? []).map((ev) => ({
        id: ev.id,
        text: ev.text || '',
        claimId: ev.claim_id ?? undefined,
        supports: ev.supports ?? undefined,
        evidenceSpan: ev.evidence_span ?? null,
      })),
    };
  });

  const entities = [...entityPageMap.values()].map((e) => ({
    id: e.id,
    name: e.name,
    type: e.type,
    pages: [...e.pages].sort((a, b) => a - b),
  }));

  return {
    chunks: {
      chunks: adaptedChunks,
      limitations: payload.limitations,
      coveragePreview: payload.coverage_preview ?? null,
    },
    entities: { entities },
    relationships: { relationships: [] },
    trace: {
      trace: {
        document: payload.document?.title || payload.document?.id,
        evidence: evidenceTrace,
        claims: claimTrace,
        entities: entities.map((e) => ({ label: `${e.name} (${e.type})`, entityId: e.id })),
        analyses: [],
      },
    },
  };
}

export function adaptGraphSnapshot(snapshot: BackendGraphSnapshotResponse): GraphOverview {
  const entities: GraphEntity[] = snapshot.nodes.map((node) => {
    const props = node.properties ?? {};
    const nodeType = pickPrimaryLabel(node.labels);
    const label =
      asString(props.name) ??
      asString(props.title) ??
      asString(props.statement)?.slice(0, 64) ??
      asString(props.text)?.slice(0, 48) ??
      node.id;
    const description =
      asString(props.description) ??
      asString(props.statement) ??
      asString(props.text)?.slice(0, 200);

    const sanitizedProps: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(props)) {
      if (k !== 'embedding') sanitizedProps[k] = v;
    }

    return {
      id: node.id,
      label,
      type: nodeType,
      labels: node.labels,
      description,
      properties: sanitizedProps,
    };
  });

  const entityIds = new Set(entities.map((e) => e.id));
  const relationships: GraphRelationship[] = snapshot.edges
    .filter((edge) => entityIds.has(edge.source_id) && entityIds.has(edge.target_id))
    .map((edge, idx) => ({
      id: edge.id || `${edge.source_id}--${edge.relationship_type}--${edge.target_id}--${idx}`,
      source: edge.source_id,
      target: edge.target_id,
      type: edge.relationship_type,
      properties: edge.properties,
    }));

  return {
    entities,
    relationships,
    bounded: Boolean(snapshot.bounded),
    limit: snapshot.limit,
  };
}

export function adaptGraphSummary(summary: BackendGraphSummaryResponse): GraphSummary {
  return {
    entities: summary.entities,
    relationships: summary.relationships,
    documents: summary.documents,
    entityTypes: summary.entity_types,
    relationshipTypes: summary.relationship_types,
    totalNodes: summary.total_nodes,
    totalRelationships: summary.total_relationships,
    chunks: summary.chunks,
    claims: summary.claims,
    evidence: summary.evidence,
    bounded: summary.bounded,
  };
}

export function adaptGraphSearch(resp: BackendGraphSearchResponse): GraphSearchResult[] {
  return resp.results.map((item) => ({
    id: item.id,
    label: item.label,
    type: item.type,
    score: item.score,
    matchField: 'name / title / text',
  }));
}

export function adaptGraphEntityDetails(detail: BackendGraphEntityDetailResponse): GraphEntityDetails {
  return {
    id: detail.id,
    name: detail.name,
    type: detail.type,
    labels: detail.labels,
    description: detail.description ?? undefined,
    properties: detail.properties,
    relationships: (detail.relationships ?? []).map((rel) => ({
      relationshipId: rel.relationship_id,
      type: rel.type,
      direction: rel.direction,
      entityId: rel.entity_id,
      entityLabel: rel.entity_label,
      entityType: rel.entity_type,
    })),
    evidence: (detail.evidence ?? []).map((ev) => ({
      id: ev.id,
      claim: ev.claim,
      documentId: ev.document_id,
      documentTitle: ev.document_title,
      page: ev.page ?? undefined,
    })),
    sourceDocuments: (detail.source_documents ?? []).map((doc) => ({
      id: doc.id,
      title: doc.title,
      type: doc.type ?? undefined,
      pages: doc.pages ?? [],
    })),
    analyses: [],
  };
}

export function validateSearchResponse(data: unknown): data is BackendSearchResponse {
  if (!data || typeof data !== 'object') return false;
  const candidate = data as Partial<BackendSearchResponse>;
  return (
    typeof candidate.request_id === 'string' &&
    typeof candidate.query === 'string' &&
    typeof candidate.retrieval_status === 'string' &&
    Array.isArray(candidate.chunks) &&
    Array.isArray(candidate.evidence)
  );
}

export function validateEvidenceDetailResponse(data: unknown): data is BackendEvidenceDetailResponse {
  if (!data || typeof data !== 'object') return false;
  const candidate = data as Partial<BackendEvidenceDetailResponse>;
  return typeof candidate.evidence_id === 'string';
}
