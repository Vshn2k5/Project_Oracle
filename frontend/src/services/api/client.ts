import axios from 'axios';
import type { InternalAxiosRequestConfig } from 'axios';
import { getApiBaseUrl, getApiTimeoutMs, isAuthenticatedMode } from '../../config/runtimeMode';
import { authService } from '../auth';

const apiClient = axios.create({
  baseURL: getApiBaseUrl(),
  timeout: getApiTimeoutMs(30000),
  headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (isAuthenticatedMode()) {
    const token = authService.getToken();
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401 && isAuthenticatedMode()) {
      authService.logout();
      window.location.assign('/');
    }
    return Promise.reject(error);
  },
);

export type BackendFailureKind =
  | 'cancelled'
  | 'timeout'
  | 'backend_unavailable'
  | 'database_unavailable'
  | 'not_found'
  | 'validation_error'
  | 'http_error';

export interface ClassifiedApiError {
  kind: BackendFailureKind;
  message: string;
  status?: number;
}

export function classifyApiError(error: unknown, fallback = 'Request failed.'): ClassifiedApiError {
  if (axios.isCancel(error) || (error instanceof DOMException && error.name === 'AbortError')) {
    return { kind: 'cancelled', message: 'Request cancelled.' };
  }
  if (axios.isAxiosError(error)) {
    const status = error.response?.status;
    const rawDetail = (error.response?.data as { detail?: unknown } | undefined)?.detail;
    const detail = typeof rawDetail === 'string' && rawDetail.trim() ? rawDetail.trim() : null;

    if (error.code === 'ECONNABORTED' || error.message.toLowerCase().includes('timeout')) {
      return {
        kind: 'timeout',
        status,
        message: 'Backend request timed out. If the server just started, cold initialization may take up to ~50s.',
      };
    }
    if (!error.response) {
      return {
        kind: 'backend_unavailable',
        message: `Cannot reach Project Oracle API at ${getApiBaseUrl()}. Verify the FastAPI server is running.`,
      };
    }
    if (status === 503) {
      return {
        kind: 'database_unavailable',
        status,
        message: detail || 'Knowledge graph database or backend subsystem is currently unavailable (HTTP 503).',
      };
    }
    if (status === 404) {
      return { kind: 'not_found', status, message: detail || 'Requested resource was not found.' };
    }
    if (status === 422) {
      return { kind: 'validation_error', status, message: detail || 'Request validation failed.' };
    }
    return { kind: 'http_error', status, message: detail || error.message || fallback };
  }
  if (error instanceof Error) {
    return { kind: 'http_error', message: error.message || fallback };
  }
  return { kind: 'http_error', message: fallback };
}

export default apiClient;
