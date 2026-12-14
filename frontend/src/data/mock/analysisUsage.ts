import type { DocumentAnalysisUsage } from '../../types/documents';

export const mockDocumentAnalysisUsage: Record<string, DocumentAnalysisUsage[]> = {
  'DOC-001': [
    { id: 'demo-analysis-1', title: 'Flood mitigation prioritization', status: 'verified', evidenceReferences: 12 },
    { id: 'demo-analysis-2', title: 'Infrastructure impact assessment', status: 'partially_verified', evidenceReferences: 8 },
  ],
};
