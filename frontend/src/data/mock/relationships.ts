import type { DocumentRelationship } from '../../types/documents';

export const mockDocumentRelationships: Record<string, DocumentRelationship[]> = {
  'DOC-001': [
    { sourceEntity: 'Tier-1 Flash Flood Hazard', relationship: 'INUNDATES', targetEntity: 'Aluva Lowland Corridor', page: 1 },
    { sourceEntity: 'Aluva Lowland Corridor', relationship: 'LOCATED_IN', targetEntity: 'Periyar River Basin', page: 1 },
    { sourceEntity: 'NH 544 Bridge Approaches', relationship: 'CROSSES', targetEntity: 'Periyar River Basin', page: 43 },
    { sourceEntity: 'Aluva UC College Shelter', relationship: 'SERVES', targetEntity: 'Aluva Lowland Corridor', page: 43 },
    { sourceEntity: 'Kerala SDMA Response SOP', relationship: 'GOVERNS', targetEntity: 'District Disaster Management Authority', page: 1 },
  ],
  'DOC-002': [
    { sourceEntity: '1-in-100 Year Flood Envelope', relationship: 'THREATENS', targetEntity: 'Kalamassery Industrial Zone', page: 1 },
    { sourceEntity: 'HEC-RAS 2D Simulation', relationship: 'ESTIMATES_RISK_FOR', targetEntity: '1-in-100 Year Flood Envelope', page: 1 },
  ],
  'DOC-003': [
    { sourceEntity: 'Severe Canal Siltation', relationship: 'REDUCES_CAPACITY_OF', targetEntity: 'Mullassery Canal', page: 1 },
    { sourceEntity: 'Tidal Sluice Regulators', relationship: 'CONTROLS_FLOW_IN', targetEntity: 'Thevara-Perandoor Canal', page: 1 },
    { sourceEntity: 'Kochi Municipal Corporation', relationship: 'MAINTAINS', targetEntity: 'Mullassery Canal', page: 1 },
  ],
};
