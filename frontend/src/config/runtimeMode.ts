/**
 * Explicit runtime mode & standardized API URL configuration for Project Oracle.
 *
 * Separates UI Preview, Local Read-Only Integration, and Authenticated Production
 * modes cleanly without coupling mock authentication to live data retrieval.
 */

export type AppRuntimeMode = 'preview' | 'local_integration' | 'authenticated';

export function normalizeApiBaseUrl(raw?: string): string {
  const fallback = 'http://127.0.0.1:8000/api/v1';
  const trimmed = (raw ?? '').trim().replace(/\/+$/, '');
  if (!trimmed) return fallback;
  if (/\/api\/v1$/i.test(trimmed)) return trimmed;
  if (/\/api$/i.test(trimmed)) return `${trimmed}/v1`;
  return `${trimmed}/api/v1`;
}

export function getApiBaseUrl(): string {
  return normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL);
}

export function getApiTimeoutMs(defaultMs = 30000): number {
  const raw = Number(import.meta.env.VITE_API_TIMEOUT_MS);
  if (Number.isFinite(raw) && raw >= 1000) return raw;
  return defaultMs;
}

export function getRuntimeMode(): AppRuntimeMode {
  const configured = String(import.meta.env.VITE_APP_MODE ?? '').trim().toLowerCase();
  if (configured === 'preview' || configured === 'local_integration' || configured === 'authenticated') {
    return configured;
  }

  // Legacy flag compatibility: explicit mock-data flag selects preview mode
  if (import.meta.env.VITE_USE_MOCK_DATA === 'true' || import.meta.env.VITE_USE_MOCK_AUTH === 'true') {
    return 'preview';
  }

  return 'local_integration';
}

export function isPreviewDataMode(): boolean {
  return getRuntimeMode() === 'preview';
}

export function isLocalIntegrationMode(): boolean {
  return getRuntimeMode() === 'local_integration';
}

export function isAuthenticatedMode(): boolean {
  return getRuntimeMode() === 'authenticated';
}

export function getRuntimeModeLabel(): string {
  const mode = getRuntimeMode();
  if (mode === 'preview') return 'Preview Mode (Mock Data)';
  if (mode === 'authenticated') return 'Authenticated Backend Mode';
  return 'Local Integration Mode (Read-Only AuraDB)';
}
