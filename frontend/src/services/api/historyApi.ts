import { isPreviewDataMode } from '../../config/runtimeMode';
import type {
  AnalysisItemSummary,
  AnalysisRecordDetail,
  AnalysisSummaryStats,
} from '../../types/history';
import {
  mockAnalysisDetails,
  mockHistoryStats,
  mockHistorySummaries,
} from '../../data/mock/historyData';

export interface HistoryListParams {
  search?: string;
  status?: string;
  category?: string;
  dateRange?: string;
  page?: number;
  pageSize?: number;
}

export const historyApi = {
  isPreviewData: () => isPreviewDataMode(),

  async getHistoryList(params: HistoryListParams = {}): Promise<{
    items: AnalysisItemSummary[];
    total: number;
    livePersistenceAvailable?: boolean;
  }> {
    if (!isPreviewDataMode()) {
      return { items: [], total: 0, livePersistenceAvailable: false };
    }

    await new Promise((r) => setTimeout(r, 200));
    let items = [...mockHistorySummaries];

    if (params.search?.trim()) {
      const q = params.search.trim().toLowerCase();
      items = items.filter(
        (item) =>
          item.question.toLowerCase().includes(q) ||
          item.summaryText.toLowerCase().includes(q) ||
          item.id.toLowerCase().includes(q) ||
          item.displayId.toLowerCase().includes(q),
      );
    }

    if (params.status && params.status !== 'All') {
      const stMap: Record<string, string> = {
        Verified: 'verified',
        'Partially Verified': 'partially_verified',
        'Conflicting Evidence': 'conflicting',
        'Insufficient Evidence': 'insufficient',
        Failed: 'failed',
      };
      const target = stMap[params.status] ?? params.status;
      items = items.filter((item) => item.status === target);
    }

    if (params.category && params.category !== 'All') {
      items = items.filter((item) => item.category === params.category);
    }

    return { items, total: items.length, livePersistenceAvailable: false };
  },

  async getSummaryStats(): Promise<AnalysisSummaryStats> {
    if (!isPreviewDataMode()) {
      return {
        total: 0,
        verified: 0,
        partiallyVerified: 0,
        needsReview: 0,
        failed: 0,
      };
    }
    return mockHistoryStats;
  },

  async getAnalysisDetail(analysisId: string): Promise<AnalysisRecordDetail> {
    if (!isPreviewDataMode()) {
      throw new Error(
        `Analysis persistence is not implemented in Stage 8.1 (cannot load ${analysisId}). Switch VITE_APP_MODE=preview to inspect illustration fixtures.`,
      );
    }
    const detail = mockAnalysisDetails[analysisId] ?? mockAnalysisDetails['ANL-2026-089'];
    if (!detail) throw new Error(`Preview analysis ${analysisId} not found`);
    return { ...detail, id: analysisId };
  },

  async rerunAnalysis(_analysisId: string): Promise<{ newAnalysisId: string }> {
    if (!isPreviewDataMode()) {
      throw new Error('Analysis re-run is unavailable while specialist LLM inference is frozen.');
    }
    return { newAnalysisId: `PREVIEW-${Date.now().toString().slice(-6)}` };
  },

  async archiveAnalysis(_analysisId: string): Promise<{ success: boolean }> {
    if (!isPreviewDataMode()) {
      throw new Error('Analysis archiving is not implemented in read-only Stage 8.1 mode.');
    }
    return { success: true };
  },
};
