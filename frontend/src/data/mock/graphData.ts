import type { GraphEntity, GraphRelationship, GraphEntityDetails, GraphRelationshipDetails, GraphSearchResult } from '../../types/graph';

/* ──────────────────────────────────────────────────────────────────────────────
 *  Mock Knowledge Graph Data — Ernakulam Flood Resilience Domain
 *
 *  This data models the structured knowledge Oracle extracts from documents.
 *  All entity types, relationships, and evidence follow the domain ontology.
 * ────────────────────────────────────────────────────────────────────────────── */

// ── Entities ────────────────────────────────────────────────────────────────

export const mockGraphEntities: GraphEntity[] = [
  // Locations
  { id: 'ENT-001', label: 'Central River Corridor', type: 'Location', description: 'The central river corridor in Ernakulam, identified as a high flood risk area with significant population exposure and critical infrastructure.' },
  { id: 'ENT-002', label: 'Ernakulam', type: 'Location', description: 'Ernakulam district in Kerala, a major urban center vulnerable to monsoon flooding and tidal surges.' },
  { id: 'ENT-003', label: 'Periyar River Basin', type: 'Location', description: 'The Periyar River basin spanning central Kerala, the primary watershed affecting flood dynamics in Ernakulam.' },
  { id: 'ENT-004', label: 'Aluva Lowland Corridor', type: 'Location', description: 'Low-lying corridor near Aluva town, historically prone to riverine flooding from the Periyar.' },
  { id: 'ENT-005', label: 'Kalamassery Industrial Zone', type: 'Location', description: 'Major industrial area in Ernakulam with critical economic assets at flood risk.' },
  { id: 'ENT-006', label: 'Fort Kochi', type: 'Location', description: 'Historic coastal area vulnerable to tidal surges and waterlogging during monsoon.' },
  { id: 'ENT-007', label: 'Mattancherry', type: 'Location', description: 'Dense urban area in western Ernakulam with aging drainage infrastructure.' },
  { id: 'ENT-008', label: 'Edappally', type: 'Location', description: 'Rapidly urbanizing area with increasing flood vulnerability due to reduced natural drainage.' },

  // Flood Hazards
  { id: 'ENT-010', label: 'Flash Flood Risk Zone A', type: 'Flood Hazard', description: 'Tier-1 flash flood hazard zone along the central river corridor, with rapid onset flooding potential.' },
  { id: 'ENT-011', label: '1-in-100 Year Flood Envelope', type: 'Flood Hazard', description: 'Modeled flood extent for a 1-in-100 year return period event based on HEC-RAS 2D simulation.' },
  { id: 'ENT-012', label: 'Tidal Surge Hazard', type: 'Flood Hazard', description: 'Coastal flooding hazard from high-tide storm surge events affecting Fort Kochi and Mattancherry.' },
  { id: 'ENT-013', label: 'Urban Waterlogging', type: 'Flood Hazard', description: 'Chronic waterlogging due to inadequate urban drainage, exacerbated by rapid land-use change.' },
  { id: 'ENT-014', label: 'Severe Canal Siltation', type: 'Flood Hazard', description: 'Critical siltation in urban canal network reducing drainage capacity by an estimated 40%.' },

  // Infrastructure
  { id: 'ENT-020', label: 'Drainage Network', type: 'Infrastructure', description: 'Primary stormwater drainage network serving the central Ernakulam urban area.' },
  { id: 'ENT-021', label: 'NH 544 Bridge Approaches', type: 'Infrastructure', description: 'National Highway 544 bridge approach roads crossing the Periyar, vulnerable during high-flow events.' },
  { id: 'ENT-022', label: 'Mullassery Canal', type: 'Infrastructure', description: 'Major drainage canal in Kochi handling significant stormwater volume during monsoon.' },
  { id: 'ENT-023', label: 'Thevara-Perandoor Canal', type: 'Infrastructure', description: 'Secondary drainage canal connecting inland areas to the backwaters.' },
  { id: 'ENT-024', label: 'Tidal Sluice Regulators', type: 'Infrastructure', description: 'Automated sluice gates controlling tidal backflow into the urban canal system.' },
  { id: 'ENT-025', label: 'Aluva UC College Shelter', type: 'Infrastructure', description: 'Designated flood relief shelter with capacity for 500 evacuees.' },

  // Policies
  { id: 'ENT-030', label: 'Flood Management Policy', type: 'Policy', description: 'Comprehensive flood management policy framework for Ernakulam district.' },
  { id: 'ENT-031', label: 'Kerala SDMA Response SOP', type: 'Policy', description: 'Standard Operating Procedures for flood response issued by Kerala State Disaster Management Authority.' },
  { id: 'ENT-032', label: 'NDRF Deployment Protocol', type: 'Policy', description: 'National Disaster Response Force deployment and coordination protocol for Kerala.' },

  // Budgets
  { id: 'ENT-040', label: 'Municipal Budget 2024', type: 'Budget', description: 'Kochi Municipal Corporation annual budget allocation for FY 2024-25, including disaster preparedness.' },
  { id: 'ENT-041', label: 'Drainage Upgrade Fund', type: 'Budget', description: 'Dedicated capital fund for drainage infrastructure modernization across Ernakulam.' },

  // Interventions
  { id: 'ENT-050', label: 'Drainage Upgrade Program', type: 'Intervention', description: 'Multi-phase program to upgrade and expand the urban stormwater drainage network.' },
  { id: 'ENT-051', label: 'Early Warning System', type: 'Intervention', description: 'Real-time flood early warning system using river gauge and rainfall monitoring.' },
  { id: 'ENT-052', label: 'Canal Dredging Program', type: 'Intervention', description: 'Scheduled dredging program to restore design capacity of urban canals.' },

  // Population
  { id: 'ENT-060', label: 'Population (High Risk)', type: 'Population', description: 'Population segments in high flood-risk zones requiring priority evacuation planning.' },
  { id: 'ENT-061', label: 'Vulnerable Communities', type: 'Population', description: 'Socially and economically vulnerable communities with limited flood-coping capacity.' },

  // Organizations
  { id: 'ENT-070', label: 'DDMA Ernakulam', type: 'Organization', description: 'District Disaster Management Authority, Ernakulam — primary coordinating body for disaster response.' },
  { id: 'ENT-071', label: 'Kochi Municipal Corporation', type: 'Organization', description: 'Urban local body responsible for infrastructure maintenance and flood preparedness in Kochi.' },
  { id: 'ENT-072', label: 'Kerala SDMA', type: 'Organization', description: 'Kerala State Disaster Management Authority overseeing state-level disaster planning.' },

  // Documents
  { id: 'ENT-080', label: 'Ernakulam DDMP 2023', type: 'Document', description: 'Ernakulam District Disaster Management Plan, 2023 edition — primary reference document.' },
  { id: 'ENT-081', label: 'Flood Risk Assessment Report', type: 'Document', description: 'Technical flood risk assessment for Ernakulam using hydrological modeling.' },
  { id: 'ENT-082', label: 'Drainage Master Plan', type: 'Document', description: 'Comprehensive drainage infrastructure assessment and upgrade master plan for Kochi.' },

  // Claims
  { id: 'ENT-090', label: 'Flash flood risk exceeds threshold', type: 'Claim', description: 'Claim that flash flood risk in the central corridor exceeds acceptable safety thresholds.' },
  { id: 'ENT-091', label: 'Drainage capacity reduced by 40%', type: 'Claim', description: 'Documented claim that canal siltation has reduced drainage capacity by approximately 40%.' },
];

// ── Relationships ───────────────────────────────────────────────────────────

export const mockGraphRelationships: GraphRelationship[] = [
  // AFFECTS — Hazards affect locations
  { id: 'REL-001', source: 'ENT-010', target: 'ENT-001', type: 'AFFECTS' },
  { id: 'REL-002', source: 'ENT-011', target: 'ENT-005', type: 'AFFECTS' },
  { id: 'REL-003', source: 'ENT-012', target: 'ENT-006', type: 'AFFECTS' },
  { id: 'REL-004', source: 'ENT-013', target: 'ENT-008', type: 'AFFECTS' },
  { id: 'REL-005', source: 'ENT-014', target: 'ENT-022', type: 'AFFECTS' },
  { id: 'REL-006', source: 'ENT-010', target: 'ENT-004', type: 'AFFECTS' },
  { id: 'REL-007', source: 'ENT-011', target: 'ENT-001', type: 'AFFECTS' },
  { id: 'REL-008', source: 'ENT-012', target: 'ENT-007', type: 'AFFECTS' },

  // LOCATED_IN — Spatial containment
  { id: 'REL-010', source: 'ENT-001', target: 'ENT-002', type: 'LOCATED_IN' },
  { id: 'REL-011', source: 'ENT-004', target: 'ENT-003', type: 'LOCATED_IN' },
  { id: 'REL-012', source: 'ENT-005', target: 'ENT-002', type: 'LOCATED_IN' },
  { id: 'REL-013', source: 'ENT-006', target: 'ENT-002', type: 'LOCATED_IN' },
  { id: 'REL-014', source: 'ENT-007', target: 'ENT-002', type: 'LOCATED_IN' },
  { id: 'REL-015', source: 'ENT-008', target: 'ENT-002', type: 'LOCATED_IN' },
  { id: 'REL-016', source: 'ENT-020', target: 'ENT-001', type: 'LOCATED_IN' },
  { id: 'REL-017', source: 'ENT-021', target: 'ENT-003', type: 'LOCATED_IN' },
  { id: 'REL-018', source: 'ENT-022', target: 'ENT-002', type: 'LOCATED_IN' },
  { id: 'REL-019', source: 'ENT-023', target: 'ENT-002', type: 'LOCATED_IN' },
  { id: 'REL-020', source: 'ENT-025', target: 'ENT-004', type: 'LOCATED_IN' },

  // HAS_RISK — Locations have population risk
  { id: 'REL-025', source: 'ENT-001', target: 'ENT-060', type: 'HAS_RISK' },
  { id: 'REL-026', source: 'ENT-006', target: 'ENT-061', type: 'HAS_RISK' },
  { id: 'REL-027', source: 'ENT-004', target: 'ENT-060', type: 'HAS_RISK' },

  // MITIGATES — Interventions mitigate hazards
  { id: 'REL-030', source: 'ENT-050', target: 'ENT-013', type: 'MITIGATES' },
  { id: 'REL-031', source: 'ENT-051', target: 'ENT-010', type: 'MITIGATES' },
  { id: 'REL-032', source: 'ENT-052', target: 'ENT-014', type: 'MITIGATES' },

  // FUNDED_BY — Interventions funded by budgets
  { id: 'REL-035', source: 'ENT-050', target: 'ENT-041', type: 'FUNDED_BY' },
  { id: 'REL-036', source: 'ENT-052', target: 'ENT-040', type: 'FUNDED_BY' },

  // GOVERNED_BY — Policies govern organizations
  { id: 'REL-040', source: 'ENT-030', target: 'ENT-070', type: 'GOVERNED_BY' },
  { id: 'REL-041', source: 'ENT-031', target: 'ENT-072', type: 'GOVERNED_BY' },
  { id: 'REL-042', source: 'ENT-032', target: 'ENT-070', type: 'GOVERNED_BY' },

  // REQUIRES — Interventions require infrastructure
  { id: 'REL-045', source: 'ENT-050', target: 'ENT-020', type: 'REQUIRES' },
  { id: 'REL-046', source: 'ENT-052', target: 'ENT-022', type: 'REQUIRES' },

  // MAINTAINS — Organizations maintain infrastructure
  { id: 'REL-050', source: 'ENT-071', target: 'ENT-022', type: 'MAINTAINS' },
  { id: 'REL-051', source: 'ENT-071', target: 'ENT-023', type: 'MAINTAINS' },
  { id: 'REL-052', source: 'ENT-070', target: 'ENT-025', type: 'MAINTAINS' },

  // MENTIONED_IN — Entities mentioned in documents
  { id: 'REL-060', source: 'ENT-010', target: 'ENT-080', type: 'MENTIONED_IN' },
  { id: 'REL-061', source: 'ENT-031', target: 'ENT-080', type: 'MENTIONED_IN' },
  { id: 'REL-062', source: 'ENT-011', target: 'ENT-081', type: 'MENTIONED_IN' },
  { id: 'REL-063', source: 'ENT-005', target: 'ENT-081', type: 'MENTIONED_IN' },
  { id: 'REL-064', source: 'ENT-022', target: 'ENT-082', type: 'MENTIONED_IN' },
  { id: 'REL-065', source: 'ENT-023', target: 'ENT-082', type: 'MENTIONED_IN' },
  { id: 'REL-066', source: 'ENT-070', target: 'ENT-080', type: 'MENTIONED_IN' },
  { id: 'REL-067', source: 'ENT-001', target: 'ENT-080', type: 'MENTIONED_IN' },

  // SUPPORTED_BY — Claims supported by evidence/documents
  { id: 'REL-070', source: 'ENT-090', target: 'ENT-080', type: 'SUPPORTED_BY' },
  { id: 'REL-071', source: 'ENT-091', target: 'ENT-082', type: 'SUPPORTED_BY' },
  { id: 'REL-072', source: 'ENT-090', target: 'ENT-081', type: 'SUPPORTED_BY' },

  // CONTROLS — Infrastructure controls other infrastructure
  { id: 'REL-075', source: 'ENT-024', target: 'ENT-023', type: 'CONTROLS' },
];

// ── Entity details (simulates GET /api/graph/entity/:id) ────────────────────

export function getMockEntityDetails(entityId: string): GraphEntityDetails | null {
  const entity = mockGraphEntities.find((e) => e.id === entityId);
  if (!entity) return null;

  // Build relationships from edges
  const relationships: GraphEntityDetails['relationships'] = [];
  for (const rel of mockGraphRelationships) {
    if (rel.source === entityId) {
      const target = mockGraphEntities.find((e) => e.id === rel.target);
      if (target) {
        relationships.push({
          relationshipId: rel.id,
          type: rel.type,
          direction: 'outgoing',
          entityId: target.id,
          entityLabel: target.label,
          entityType: target.type,
        });
      }
    }
    if (rel.target === entityId) {
      const source = mockGraphEntities.find((e) => e.id === rel.source);
      if (source) {
        relationships.push({
          relationshipId: rel.id,
          type: rel.type,
          direction: 'incoming',
          entityId: source.id,
          entityLabel: source.label,
          entityType: source.type,
        });
      }
    }
  }

  // Mock evidence
  const evidenceMap: Record<string, GraphEntityDetails['evidence']> = {
    'ENT-001': [
      { id: 'EV-001', claim: 'Central River Corridor identified as Tier-1 flood risk zone', documentId: 'DOC-001', documentTitle: 'Ernakulam DDMP 2023', page: 43, verification: 'verified' },
      { id: 'EV-002', claim: 'Population density exceeds safe evacuation capacity', documentId: 'DOC-001', documentTitle: 'Ernakulam DDMP 2023', page: 67, verification: 'verified' },
    ],
    'ENT-010': [
      { id: 'EV-010', claim: 'Flash flood risk exceeds acceptable thresholds for central corridor', documentId: 'DOC-001', documentTitle: 'Ernakulam DDMP 2023', page: 14, verification: 'verified' },
      { id: 'EV-011', claim: 'Peak discharge estimated at 8,500 m³/s during extreme events', documentId: 'DOC-002', documentTitle: 'Flood Risk Assessment Report', page: 28, verification: 'partially_verified' },
    ],
    'ENT-022': [
      { id: 'EV-020', claim: 'Mullassery Canal siltation reduces capacity by approximately 40%', documentId: 'DOC-003', documentTitle: 'Drainage Master Plan', page: 15, verification: 'verified' },
    ],
    'ENT-050': [
      { id: 'EV-050', claim: 'Drainage upgrade projected to reduce waterlogging by 60% in target areas', documentId: 'DOC-003', documentTitle: 'Drainage Master Plan', page: 44, verification: 'partially_verified' },
    ],
  };

  // Mock source documents
  const sourceDocMap: Record<string, GraphEntityDetails['sourceDocuments']> = {
    'ENT-001': [
      { id: 'DOC-001', title: 'Ernakulam District Disaster Management Plan 2023', pages: [1, 14, 43, 67], type: 'Risk' },
      { id: 'DOC-002', title: 'Flood Risk Assessment Report', pages: [18, 21], type: 'Risk' },
    ],
    'ENT-010': [
      { id: 'DOC-001', title: 'Ernakulam District Disaster Management Plan 2023', pages: [1, 8, 14], type: 'Risk' },
      { id: 'DOC-002', title: 'Flood Risk Assessment Report', pages: [1, 12, 28], type: 'Risk' },
    ],
    'ENT-022': [
      { id: 'DOC-003', title: 'Drainage Master Plan', pages: [1, 15, 28], type: 'Infrastructure' },
    ],
    'ENT-050': [
      { id: 'DOC-003', title: 'Drainage Master Plan', pages: [44, 52], type: 'Mitigation' },
    ],
    'ENT-030': [
      { id: 'DOC-001', title: 'Ernakulam District Disaster Management Plan 2023', pages: [1, 5], type: 'Policy' },
    ],
  };

  // Mock analyses
  const analysesMap: Record<string, GraphEntityDetails['analyses']> = {
    'ENT-001': [
      { id: 'ANL-001', title: 'Flood Mitigation Prioritization', status: 'verified', evidenceReferences: 12 },
      { id: 'ANL-002', title: 'Infrastructure Impact Assessment', status: 'partially_verified', evidenceReferences: 8 },
    ],
    'ENT-010': [
      { id: 'ANL-001', title: 'Flood Mitigation Prioritization', status: 'verified', evidenceReferences: 12 },
      { id: 'ANL-003', title: 'Budget Prioritization Analysis', status: 'verified', evidenceReferences: 5 },
    ],
    'ENT-050': [
      { id: 'ANL-002', title: 'Infrastructure Impact Assessment', status: 'partially_verified', evidenceReferences: 8 },
      { id: 'ANL-003', title: 'Budget Prioritization Analysis', status: 'verified', evidenceReferences: 5 },
    ],
  };

  return {
    id: entity.id,
    name: entity.label,
    type: entity.type,
    description: entity.description,
    properties: entity.properties,
    relationships,
    evidence: evidenceMap[entityId] ?? [],
    sourceDocuments: sourceDocMap[entityId] ?? [],
    analyses: analysesMap[entityId] ?? [],
  };
}

// ── Relationship details (simulates GET /api/graph/relationship/:id) ────────

export function getMockRelationshipDetails(relId: string): GraphRelationshipDetails | null {
  const rel = mockGraphRelationships.find((r) => r.id === relId);
  if (!rel) return null;
  const srcEntity = mockGraphEntities.find((e) => e.id === rel.source);
  const tgtEntity = mockGraphEntities.find((e) => e.id === rel.target);
  if (!srcEntity || !tgtEntity) return null;

  const evidenceMap: Record<string, GraphRelationshipDetails['evidence']> = {
    'REL-001': [{ documentId: 'DOC-001', documentTitle: 'Ernakulam DDMP 2023', page: 43 }],
    'REL-005': [{ documentId: 'DOC-003', documentTitle: 'Drainage Master Plan', page: 15 }],
    'REL-030': [{ documentId: 'DOC-003', documentTitle: 'Drainage Master Plan', page: 44 }],
    'REL-040': [{ documentId: 'DOC-001', documentTitle: 'Ernakulam DDMP 2023', page: 5 }],
    'REL-070': [
      { documentId: 'DOC-001', documentTitle: 'Ernakulam DDMP 2023', page: 14 },
      { documentId: 'DOC-002', documentTitle: 'Flood Risk Assessment Report', page: 28 },
    ],
  };

  return {
    id: rel.id,
    type: rel.type,
    sourceEntity: { id: srcEntity.id, label: srcEntity.label, type: srcEntity.type },
    targetEntity: { id: tgtEntity.id, label: tgtEntity.label, type: tgtEntity.type },
    evidence: evidenceMap[relId] ?? [],
    properties: rel.properties,
  };
}

// ── Search (simulates GET /api/graph/search?q=...) ──────────────────────────

export function mockGraphSearch(query: string): GraphSearchResult[] {
  const lower = query.toLowerCase();
  return mockGraphEntities
    .filter((e) => e.label.toLowerCase().includes(lower) || e.type.toLowerCase().includes(lower) || (e.description?.toLowerCase().includes(lower)))
    .slice(0, 12)
    .map((e) => ({
      id: e.id,
      label: e.label,
      type: e.type,
      description: e.description,
      matchField: e.label.toLowerCase().includes(lower) ? 'name' : e.type.toLowerCase().includes(lower) ? 'type' : 'description',
    }));
}
