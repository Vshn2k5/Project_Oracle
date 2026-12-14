/* ──────────────────────────────────────────────────────────────────────────────
 *  Graph Domain Types for Project Oracle
 *
 *  Aligned to the authoritative backend Neo4j ontology (src/extraction/ontology.py
 *  and src/knowledge_graph/schema.py):
 *    Domain Labels: Zone, Risk, Infrastructure, Mitigation, Budget, Policy, Project
 *    Provenance:    Document, Chunk, Claim, Evidence
 * ────────────────────────────────────────────────────────────────────────────── */

export type GraphDomainEntityType =
  | 'Zone'
  | 'Risk'
  | 'Infrastructure'
  | 'Mitigation'
  | 'Budget'
  | 'Policy'
  | 'Project';

export type GraphProvenanceEntityType = 'Document' | 'Chunk' | 'Claim' | 'Evidence';

export type GraphEntityType = GraphDomainEntityType | GraphProvenanceEntityType;

export const GRAPH_DOMAIN_ENTITY_TYPES: GraphDomainEntityType[] = [
  'Zone',
  'Risk',
  'Infrastructure',
  'Mitigation',
  'Budget',
  'Policy',
  'Project',
];

export const GRAPH_PROVENANCE_ENTITY_TYPES: GraphProvenanceEntityType[] = [
  'Document',
  'Chunk',
  'Claim',
  'Evidence',
];

export const GRAPH_ENTITY_TYPES: GraphEntityType[] = [
  ...GRAPH_DOMAIN_ENTITY_TYPES,
  ...GRAPH_PROVENANCE_ENTITY_TYPES,
];

export type GraphRelationshipType =
  | 'HAS_RISK'
  | 'AFFECTS'
  | 'REQUIRES'
  | 'FUNDS'
  | 'LOCATED_IN'
  | 'ADDRESSES'
  | 'REGULATES'
  | 'APPLIES_TO'
  | 'CONTAINS'
  | 'MENTIONS'
  | 'ABOUT'
  | 'SUPPORTED_BY'
  | 'DERIVED_FROM';

export const GRAPH_RELATIONSHIP_TYPES: string[] = [
  'HAS_RISK',
  'AFFECTS',
  'REQUIRES',
  'FUNDS',
  'LOCATED_IN',
  'ADDRESSES',
  'REGULATES',
  'APPLIES_TO',
  'CONTAINS',
  'MENTIONS',
  'ABOUT',
  'SUPPORTED_BY',
  'DERIVED_FROM',
];

export interface GraphEntity {
  id: string;
  label: string;
  type: string;
  labels?: string[];
  description?: string;
  properties?: Record<string, unknown>;
}

export interface GraphRelationship {
  id: string;
  source: string;
  target: string;
  type: string;
  properties?: Record<string, unknown>;
}

export interface GraphOverview {
  entities: GraphEntity[];
  relationships: GraphRelationship[];
  bounded?: boolean;
  limit?: number;
}

export interface GraphEntityRelationship {
  relationshipId: string;
  type: string;
  direction: 'outgoing' | 'incoming';
  entityId: string;
  entityLabel: string;
  entityType: string;
}

export interface GraphEvidence {
  id: string;
  claim: string;
  documentId: string;
  documentTitle: string;
  page?: number;
  verification?: 'verified' | 'partially_verified' | 'unverified';
}

export interface GraphSourceDocument {
  id: string;
  title: string;
  pages?: number[];
  type?: string;
}

export interface GraphAnalysisUsage {
  id: string;
  title: string;
  status: string;
  evidenceReferences: number;
}

export interface GraphEntityDetails {
  id: string;
  name: string;
  type: string;
  labels?: string[];
  description?: string;
  properties?: Record<string, unknown>;
  relationships?: GraphEntityRelationship[];
  evidence?: GraphEvidence[];
  sourceDocuments?: GraphSourceDocument[];
  analyses?: GraphAnalysisUsage[];
}

export interface GraphRelationshipEvidence {
  documentId: string;
  documentTitle: string;
  page?: number;
}

export interface GraphRelationshipDetails {
  id: string;
  type: string;
  sourceEntity: { id: string; label: string; type: string };
  targetEntity: { id: string; label: string; type: string };
  evidence?: GraphRelationshipEvidence[];
  properties?: Record<string, unknown>;
}

export interface GraphSummary {
  entities: number;
  relationships: number;
  documents: number;
  entityTypes: number;
  relationshipTypes: number;
  totalNodes?: number;
  totalRelationships?: number;
  chunks?: number;
  claims?: number;
  evidence?: number;
  bounded?: boolean;
}

export interface GraphSearchResult {
  id: string;
  label: string;
  type: string;
  description?: string;
  matchField?: string;
  score?: number;
}

export interface GraphPathStep {
  entity: { id: string; label: string; type: string };
  relationship?: { id: string; type: string; direction: 'outgoing' | 'incoming' };
}

export interface GraphPath {
  steps: GraphPathStep[];
  totalHops: number;
}

export interface GraphFilterState {
  entityTypes: Set<string>;
  relationshipTypes: Set<string>;
}
