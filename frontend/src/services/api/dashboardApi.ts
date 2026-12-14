import apiClient, { classifyApiError } from './client';
import { adaptDashboardOverview, adaptSystemStatus } from './adapters';
import type { DashboardOverview } from '../../types/dashboard';
import type {
  BackendDashboardSummaryResponse,
  BackendHealthResponse,
  BackendSystemStatusResponse,
} from '../../types/oracleApi';
import type { OracleSystemStatus } from '../../types/settings';

export const dashboardApi = {
  async getOverview(signal?: AbortSignal): Promise<DashboardOverview> {
    try {
      const [summaryRes, systemRes] = await Promise.all([
        apiClient.get<BackendDashboardSummaryResponse>('/dashboard/summary', { signal }),
        apiClient.get<BackendSystemStatusResponse>('/system/status', { signal }),
      ]);
      return adaptDashboardOverview(summaryRes.data, systemRes.data);
    } catch (error) {
      throw new Error(classifyApiError(error, 'Failed to load dashboard overview.').message);
    }
  },

  async getSystemStatus(signal?: AbortSignal): Promise<OracleSystemStatus> {
    try {
      const [sysRes, healthRes] = await Promise.all([
        apiClient.get<BackendSystemStatusResponse>('/system/status', { signal }),
        apiClient.get<BackendHealthResponse>('/health', { signal }).catch(() => null),
      ]);
      return adaptSystemStatus(sysRes.data, healthRes?.data?.version ?? '0.8.0');
    } catch (error) {
      throw new Error(classifyApiError(error, 'Failed to inspect backend system status.').message);
    }
  },
};
