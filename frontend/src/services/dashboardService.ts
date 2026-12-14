import { isPreviewDataMode } from '../config/runtimeMode';
import { dashboardApi } from './api/dashboardApi';
import type { DashboardOverview } from '../types/dashboard';

function getPreviewOverview(): DashboardOverview {
  return {
    metrics: {
      documentsIndexed: 2,
      graphEntities: 12,
      evidenceSources: 6,
      recentAnalyses: 2,
    },
    recentAnalyses: [
      {
        id: 'PREVIEW-01',
        question: '[Preview Demo] Which drainage corridors need priority inspection?',
        date: 'Preview fixture',
        status: 'partially_verified',
        evidenceCount: 3,
      },
    ],
    recentActivity: [
      {
        id: 'preview-act-1',
        label: 'Preview Mode Active (Mock Data)',
        detail: 'Switch VITE_APP_MODE=local_integration to inspect live AuraDB records.',
        occurredAt: 'Local Preview',
      },
    ],
    knowledgeBase: {
      documentsProcessed: 2,
      documentsTotal: 2,
      evidenceVerified: null,
      evidenceTotal: 6,
      graphEntities: 12,
      graphRelationships: 14,
      lastSync: 'Preview fixtures (not connected to Neo4j)',
    },
    systemStatus: {
      documentProcessing: 'unavailable',
      knowledgeGraph: 'unavailable',
      retrievalServices: 'unavailable',
      aiAgents: 'unavailable',
      verificationEngine: 'unavailable',
    },
    analysesAvailable: false,
    floodRiskMapAvailable: false,
    limitations: ['Preview mode displays illustrative demonstration values only.'],
  };
}

export const dashboardService = {
  getOverview(signal?: AbortSignal): Promise<DashboardOverview> {
    if (isPreviewDataMode()) {
      return Promise.resolve(getPreviewOverview());
    }
    return dashboardApi.getOverview(signal);
  },
};
