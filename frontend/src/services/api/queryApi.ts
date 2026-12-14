import { getApiTimeoutMs, isPreviewDataMode } from '../../config/runtimeMode';
import apiClient, { classifyApiError } from './client';
import { validateSearchResponse } from './adapters';
import type { BackendSearchRequest, BackendSearchResponse } from '../../types/oracleApi';
import type { QueryRequest, QuerySummary } from '../../types/query';

export const queryApi = {
  /**
   * Stage 8 / 8.1 Live Hybrid GraphRAG Evidence Search (POST /api/v1/retrieval/search).
   * Independent of LLM inference; operates directly against AuraDB + CPU embeddings.
   */
  async searchEvidence(
    payload: BackendSearchRequest,
    signal?: AbortSignal,
  ): Promise<BackendSearchResponse> {
    if (isPreviewDataMode()) {
      throw new Error(
        'Live Evidence Search requires Backend integration mode. Switch VITE_APP_MODE=local_integration to query AuraDB.',
      );
    }
    try {
      const { data } = await apiClient.post<unknown>('/retrieval/search', payload, {
        signal,
        timeout: Math.max(getApiTimeoutMs(20000), 30000),
      });
      if (!validateSearchResponse(data)) {
        throw new Error('Retrieval API returned an unexpected payload shape.');
      }
      return data;
    } catch (error) {
      throw new Error(classifyApiError(error, 'Hybrid retrieval search failed.').message);
    }
  },

  /**
   * Specialist multi-agent synthesis remains deferred while remote LLM inference is frozen.
   */
  async submitQuery(_payload: QueryRequest): Promise<QuerySummary> {
    throw new Error(
      'Multi-agent consensus analysis is unavailable while remote Qwen/vLLM inference is frozen. Use Hybrid Evidence Search to retrieve grounded chunks, entities, claims, and quotations from AuraDB.',
    );
  },

  async getQuery(_id: string): Promise<QuerySummary> {
    throw new Error('Multi-agent decision endpoints are not implemented in Stage 8.1.');
  },
};
