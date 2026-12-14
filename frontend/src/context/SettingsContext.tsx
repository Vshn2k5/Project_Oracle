import React, { createContext, useContext, useEffect, useState } from 'react';
import type { UserSettings } from '../types/settings';
import { mockUserSettings } from '../data/mock/settingsData';
import { settingsApi } from '../services/api/settingsApi';

interface SettingsContextType {
  settings: UserSettings;
  loading: boolean;
  updateSettings: (updates: Partial<UserSettings>) => Promise<void>;
  updateAnalysisPreferences: (updates: Partial<UserSettings['analysis']>) => Promise<void>;
  updateEvidencePreferences: (updates: Partial<UserSettings['evidence']>) => Promise<void>;
  updateNotificationPreferences: (updates: Partial<UserSettings['notifications']>) => Promise<void>;
  refreshSettings: () => Promise<void>;
}

const SettingsContext = createContext<SettingsContextType | null>(null);

export const SettingsProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [settings, setSettings] = useState<UserSettings>(mockUserSettings);
  const [loading, setLoading] = useState(true);

  const applyDomEffects = (currentSettings: UserSettings) => {
    const root = document.documentElement;
    const body = document.body;

    // 1. Theme effect
    if (currentSettings.theme === 'dark') {
      root.classList.add('dark');
    } else if (currentSettings.theme === 'light') {
      root.classList.remove('dark');
    } else {
      // System mode
      if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
        root.classList.add('dark');
      } else {
        root.classList.remove('dark');
      }
    }

    // 2. Density effect
    if (currentSettings.density === 'compact') {
      body.classList.add('density-compact');
      body.classList.remove('density-comfortable');
    } else {
      body.classList.add('density-comfortable');
      body.classList.remove('density-compact');
    }

    // 3. Motion effect
    if (currentSettings.reduceMotion) {
      body.classList.add('reduce-motion');
    } else {
      body.classList.remove('reduce-motion');
    }
  };

  const fetchSettings = async () => {
    try {
      const data = await settingsApi.getUserSettings();
      setSettings(data);
      applyDomEffects(data);
    } catch (err) {
      console.error('Failed to load settings:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSettings();
  }, []);

  const updateSettings = async (updates: Partial<UserSettings>) => {
    const updated = await settingsApi.updateUserSettings(updates);
    setSettings(updated);
    applyDomEffects(updated);
  };

  const updateAnalysisPreferences = async (updates: Partial<UserSettings['analysis']>) => {
    const newAnalysis = { ...settings.analysis, ...updates };
    await updateSettings({ analysis: newAnalysis });
  };

  const updateEvidencePreferences = async (updates: Partial<UserSettings['evidence']>) => {
    const newEvidence = { ...settings.evidence, ...updates };
    await updateSettings({ evidence: newEvidence });
  };

  const updateNotificationPreferences = async (updates: Partial<UserSettings['notifications']>) => {
    const newNotifications = { ...settings.notifications, ...updates };
    await updateSettings({ notifications: newNotifications });
  };

  return (
    <SettingsContext.Provider
      value={{
        settings,
        loading,
        updateSettings,
        updateAnalysisPreferences,
        updateEvidencePreferences,
        updateNotificationPreferences,
        refreshSettings: fetchSettings,
      }}
    >
      {children}
    </SettingsContext.Provider>
  );
};

export const useSettings = (): SettingsContextType => {
  const context = useContext(SettingsContext);
  if (!context) {
    throw new Error('useSettings must be used within a SettingsProvider');
  }
  return context;
};
