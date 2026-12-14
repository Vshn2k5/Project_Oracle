import type { DocumentEntity } from '../../types/documents';

export const mockDocumentEntities: Record<string, DocumentEntity[]> = {
  'DOC-001': [
    { id: 'ent-001-1', name: 'Periyar River Basin', type: 'Location', category: 'Location', pages: [1, 14, 43], confidence: 98 },
    { id: 'ent-001-2', name: 'Aluva Lowland Corridor', type: 'Location', category: 'Location', pages: [1, 22, 43], confidence: 96 },
    { id: 'ent-001-3', name: 'NH 544 Bridge Approaches', type: 'Infrastructure', category: 'Infrastructure', pages: [43, 44], confidence: 94 },
    { id: 'ent-001-4', name: 'Aluva UC College Shelter', type: 'Infrastructure', category: 'Infrastructure', pages: [43], confidence: 95 },
    { id: 'ent-001-5', name: 'Tier-1 Flash Flood Hazard', type: 'Risk', category: 'Risk', pages: [1, 8], confidence: 92 },
    { id: 'ent-001-6', name: 'Kerala SDMA Response SOP', type: 'Policy', category: 'Policy', pages: [1, 126], confidence: 97 },
    { id: 'ent-001-7', name: 'District Disaster Management Authority', type: 'Agency', category: 'Agency', pages: [1, 5, 43], confidence: 99 },
  ],
  'DOC-002': [
    { id: 'ent-002-1', name: 'HEC-RAS 2D Simulation', type: 'Metric', category: 'Metric', pages: [1, 12], confidence: 95 },
    { id: 'ent-002-2', name: '1-in-100 Year Flood Envelope', type: 'Risk', category: 'Risk', pages: [1, 18], confidence: 96 },
    { id: 'ent-002-3', name: 'Kalamassery Industrial Zone', type: 'Location', category: 'Location', pages: [1, 4, 38], confidence: 93 },
    { id: 'ent-002-4', name: 'Cartosat DEM Layer', type: 'Infrastructure', category: 'Infrastructure', pages: [1], confidence: 91 },
  ],
  'DOC-003': [
    { id: 'ent-003-1', name: 'Mullassery Canal', type: 'Infrastructure', category: 'Infrastructure', pages: [1, 15], confidence: 99 },
    { id: 'ent-003-2', name: 'Thevara-Perandoor Canal', type: 'Infrastructure', category: 'Infrastructure', pages: [1, 28], confidence: 97 },
    { id: 'ent-003-3', name: 'Kochi Municipal Corporation', type: 'Agency', category: 'Agency', pages: [1, 62], confidence: 99 },
    { id: 'ent-003-4', name: 'Tidal Sluice Regulators', type: 'Infrastructure', category: 'Infrastructure', pages: [1, 44], confidence: 94 },
    { id: 'ent-003-5', name: 'Severe Canal Siltation', type: 'Risk', category: 'Risk', pages: [1, 12], confidence: 93 },
  ],
};
