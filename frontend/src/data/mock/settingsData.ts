import type {
  UserSettings,
  OracleSystemStatus,
  SessionInfo,
} from '../../types/settings';

/* ──────────────────────────────────────────────────────────────────────────────
 *  Mock Data for Settings (VITE_USE_MOCK_DATA=true)
 * ────────────────────────────────────────────────────────────────────────────── */

export const mockUserSettings: UserSettings = {
  theme: 'light',
  density: 'comfortable',
  reduceMotion: false,
  analysis: {
    evidenceDisplay: 'standard',
    recommendationStyle: 'detailed',
    showAgentFindings: true,
    showSupportingFactors: true,
    showConstraints: true,
    showAlternatives: true,
    showGraphContext: true,
  },
  evidence: {
    displayMode: 'detailed',
    showSourceDocuments: true,
    showPageNumbers: true,
    showEvidenceExcerpts: true,
    showSourceTrace: true,
    showGraphRelationships: true,
    showVerificationStatus: true,
    enableSourceTraceNavigation: true,
  },
  notifications: {
    analysisCompleted: true,
    analysisRequiresReview: true,
    conflictingEvidence: true,
    documentProcessingCompleted: true,
    documentProcessingFailed: true,
    knowledgeBaseUpdates: true,
    deliveryInApp: true,
    deliveryEmail: false,
  },
};

export const mockSystemStatus: OracleSystemStatus = {
  version: 'v1.0.0',
  environment: 'development',
  overallStatus: 'operational',
  backend: 'operational',
  knowledgeBase: 'operational',
};

export const mockSessionInfo: SessionInfo = {
  lastLogin: new Date().toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }),
  sessionStatus: 'active',
};
