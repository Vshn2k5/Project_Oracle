import apiClient, { classifyApiError } from './client';
import { validateEvidenceDetailResponse } from './adapters';
import type { BackendEvidenceDetailResponse } from '../../types/oracleApi';

export const evidenceApi = {
  async getEvidenceById(
    evidenceId: string,
    signal?: AbortSignal,
  ): Promise<BackendEvidenceDetailResponse> {
    try {
      const { data } = await apiClient.get<unknown>(
        `/evidence/${encodeURIComponent(evidenceId)}`,
        { signal },
      );
      if (!validateEvidenceDetailResponse(data)) {
        throw new Error('Backend returned an invalid Evidence payload.');
      }
      return data;
    } catch (error) {
      throw new Error(classifyApiError(error, `Failed to load evidence ${evidenceId}.`).message);
    }
  },
};
