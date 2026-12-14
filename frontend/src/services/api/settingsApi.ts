import { isAuthenticatedMode, isPreviewDataMode } from '../../config/runtimeMode';
import { dashboardApi } from './dashboardApi';
import type {
  OracleSystemStatus,
  SessionInfo,
  UserSettings,
} from '../../types/settings';
import {
  mockSystemStatus,
  mockUserSettings,
} from '../../data/mock/settingsData';

const SETTINGS_STORAGE_KEY = 'oracle_ui_settings';

function readLocalSettings(): UserSettings {
  try {
    const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<UserSettings>;
      return {
        ...mockUserSettings,
        ...parsed,
        analysis: { ...mockUserSettings.analysis, ...parsed.analysis },
        evidence: { ...mockUserSettings.evidence, ...parsed.evidence },
        notifications: { ...mockUserSettings.notifications, ...parsed.notifications },
      };
    }
  } catch {
    // ignore corrupted local storage
  }
  return { ...mockUserSettings };
}

function writeLocalSettings(settings: UserSettings): void {
  try {
    localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(settings));
  } catch {
    // ignore quota errors
  }
}

export const settingsApi = {
  /** Presentation preferences stored cleanly in browser localStorage. */
  async getUserSettings(): Promise<UserSettings> {
    return readLocalSettings();
  },

  async updateUserSettings(updates: Partial<UserSettings>): Promise<UserSettings> {
    const current = readLocalSettings();
    const merged: UserSettings = {
      ...current,
      ...updates,
      analysis: updates.analysis ? { ...current.analysis, ...updates.analysis } : current.analysis,
      evidence: updates.evidence ? { ...current.evidence, ...updates.evidence } : current.evidence,
      notifications: updates.notifications
        ? { ...current.notifications, ...updates.notifications }
        : current.notifications,
    };
    writeLocalSettings(merged);
    return merged;
  },

  /** Live system availability from GET /api/v1/system/status (+ /health). */
  async getSystemStatus(): Promise<OracleSystemStatus> {
    if (isPreviewDataMode()) {
      return {
        ...mockSystemStatus,
        overallStatus: 'unavailable',
        backend: 'unavailable',
        knowledgeBase: 'unavailable',
      };
    }
    return dashboardApi.getSystemStatus();
  },

  async getSessionInfo(): Promise<SessionInfo> {
    if (isPreviewDataMode()) {
      return {
        lastLogin: 'Preview Mode (Not Authenticated)',
        sessionStatus: 'active',
        ipAddress: 'localhost preview',
      };
    }
    if (isAuthenticatedMode()) {
      return {
        lastLogin: 'Authenticated session required',
        sessionStatus: 'active',
      };
    }
    return {
      lastLogin: 'Local Read-Only Integration Session (No Backend Auth Token)',
      sessionStatus: 'active',
      ipAddress: '127.0.0.1 (localhost)',
    };
  },
};
