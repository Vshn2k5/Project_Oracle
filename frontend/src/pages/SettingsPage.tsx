import { useCallback, useEffect, useState } from 'react';
import { AppHeader } from '../components/layout/AppHeader';
import { Sidebar } from '../components/layout/Sidebar';
import { authService } from '../services/auth';
import { settingsApi } from '../services/api/settingsApi';
import { useSettings } from '../context/SettingsContext';
import type { UserProfile } from '../types/auth';
import type {
  OracleSystemStatus,
  SessionInfo,
  UserSettings,
  ThemeMode,
  InterfaceDensity,
  AnalysisPreferences,
  EvidencePreferences,
  NotificationPreferences,
} from '../types/settings';

import { AccountSection } from '../components/settings/AccountSection';
import { AppearanceSection } from '../components/settings/AppearanceSection';
import { AnalysisPreferencesSection } from '../components/settings/AnalysisPreferencesSection';
import { EvidencePreferencesSection } from '../components/settings/EvidencePreferencesSection';
import { NotificationsSection } from '../components/settings/NotificationsSection';
import { SystemStatusSection } from '../components/settings/SystemStatusSection';
import { SecuritySection } from '../components/settings/SecuritySection';

import {
  User,
  Sun,
  Cpu,
  FileSearch,
  Bell,
  Server,
  Shield,
  Save,
  Check,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

type SettingsTab =
  | 'account'
  | 'appearance'
  | 'analysis'
  | 'evidence'
  | 'notifications'
  | 'system'
  | 'security';

export default function SettingsPage() {
  const [user, setUser] = useState<UserProfile | null>(() => authService.getCurrentUser());
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<SettingsTab>('account');

  // Use global Settings Context
  const {
    settings,
    loading,
    updateSettings,
    refreshSettings,
  } = useSettings();

  // Local unsaved changes state for user draft tracking
  const [draftSettings, setDraftSettings] = useState<UserSettings | null>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveToast, setSaveToast] = useState(false);
  const [systemStatus, setSystemStatus] = useState<OracleSystemStatus | null>(null);
  const [systemLoading, setSystemLoading] = useState(false);
  const [systemError, setSystemError] = useState<string | null>(null);
  const [sessionInfo, setSessionInfo] = useState<SessionInfo | null>(null);

  const loadSystemDiagnostics = useCallback(async () => {
    setSystemLoading(true);
    setSystemError(null);
    try {
      const [sys, sess] = await Promise.all([
        settingsApi.getSystemStatus(),
        settingsApi.getSessionInfo(),
      ]);
      setSystemStatus(sys);
      setSessionInfo(sess);
    } catch (cause) {
      setSystemError(cause instanceof Error ? cause.message : 'Unable to probe backend system status.');
    } finally {
      setSystemLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSystemDiagnostics();
    return () => {
      void refreshSettings;
    };
  }, [loadSystemDiagnostics, refreshSettings]);

  // Sync active settings into draft if draft is null or clean
  const currentSettings = draftSettings ?? settings;

  if (!user) return null;

  const markDirty = (newDraft: UserSettings) => {
    setDraftSettings(newDraft);
    setIsDirty(true);
  };

  const handleUpdateSettings = (updates: Partial<UserSettings>) => {
    const updated = { ...currentSettings, ...updates };
    markDirty(updated);
  };

  const handleUpdateAnalysis = (updates: Partial<AnalysisPreferences>) => {
    const updated = {
      ...currentSettings,
      analysis: { ...currentSettings.analysis, ...updates },
    };
    markDirty(updated);
  };

  const handleUpdateEvidence = (updates: Partial<EvidencePreferences>) => {
    const updated = {
      ...currentSettings,
      evidence: { ...currentSettings.evidence, ...updates },
    };
    markDirty(updated);
  };

  const handleUpdateNotifications = (updates: Partial<NotificationPreferences>) => {
    const updated = {
      ...currentSettings,
      notifications: { ...currentSettings.notifications, ...updates },
    };
    markDirty(updated);
  };

  const handleSaveAll = async () => {
    if (!currentSettings) return;
    setSaving(true);
    try {
      await updateSettings(currentSettings);
      setDraftSettings(null);
      setIsDirty(false);
      setSaveToast(true);
      setTimeout(() => setSaveToast(false), 3500);
    } catch (err) {
      console.error('Failed to save settings:', err);
    } finally {
      setSaving(false);
    }
  };

  const handleReset = () => {
    setDraftSettings(null);
    setIsDirty(false);
  };

  const handleUpdateProfile = async (updates: { name: string; email: string }) => {
    const currentUser = authService.getCurrentUser();
    if (currentUser) {
      const updatedUser: UserProfile = { ...currentUser, ...updates };
      authService.updateUser(updatedUser);
      setUser(updatedUser);
    }
  };

  const userTabs: { id: SettingsTab; label: string; icon: React.FC<{ className?: string }> }[] = [
    { id: 'account', label: 'Account & Identity', icon: User },
    { id: 'appearance', label: 'Appearance & Themes', icon: Sun },
    { id: 'analysis', label: 'Analysis Display', icon: Cpu },
    { id: 'evidence', label: 'Evidence & Verification', icon: FileSearch },
  ];

  const systemTabs: { id: SettingsTab; label: string; icon: React.FC<{ className?: string }> }[] = [
    { id: 'notifications', label: 'Notification Rules', icon: Bell },
    { id: 'system', label: 'System & Architecture', icon: Server },
    { id: 'security', label: 'Security & Session Audit', icon: Shield },
  ];

  return (
    <div className="min-h-screen bg-[#f8fafc] text-slate-900 lg:flex font-sans antialiased">
      {/* Sidebar Navigation */}
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      {/* Main Content Area */}
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader
          user={user}
          onMenuClick={() => setSidebarOpen(true)}
          section="Settings"
        />

        <main className="mx-auto w-full max-w-[1520px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {/* Executive Header Banner */}
          <div className="relative isolate mb-6 overflow-hidden rounded-2xl border border-slate-800/80 bg-gradient-to-r from-[#061426] via-[#0a1e36] to-[#092640] p-6 sm:p-7 text-white shadow-xl shadow-slate-900/10">
            <div aria-hidden="true" className="pointer-events-none absolute -right-16 -top-24 h-64 w-64 rounded-full bg-cyan-500/15 blur-3xl" />
            <div aria-hidden="true" className="pointer-events-none absolute left-1/3 -bottom-20 h-48 w-48 rounded-full bg-blue-600/10 blur-2xl" />

            <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3 py-1 text-[10px] font-bold uppercase tracking-widest text-cyan-300">
                    <ShieldCheck className="h-3 w-3 text-cyan-400" />
                    Institutional System Governance
                  </span>
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-[10px] font-medium text-slate-300">
                    <Sparkles className="h-3 w-3 text-amber-300" />
                    Oracle Local Stack (v0.8.0)
                  </span>
                </div>
                <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                  System Preferences & Configuration
                </h1>
                <p className="mt-1.5 max-w-2xl text-xs sm:text-sm text-slate-300 leading-relaxed">
                  Manage user identity, presentation density, evidence verification parameters, and real-time system health diagnostics.
                </p>
              </div>

              {/* Save / Reset Actions */}
              <div className="flex items-center gap-3 shrink-0">
                {isDirty && (
                  <button
                    type="button"
                    onClick={handleReset}
                    className="rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-xs font-semibold text-white hover:bg-white/20 transition-all flex items-center gap-2 backdrop-blur-md shadow-sm"
                  >
                    <RotateCcw className="h-3.5 w-3.5 text-slate-300" />
                    Discard Changes
                  </button>
                )}
                <button
                  type="button"
                  onClick={handleSaveAll}
                  disabled={saving || !currentSettings}
                  className={`rounded-xl px-5 py-2.5 text-xs font-bold transition-all flex items-center gap-2 shadow-lg ${
                    isDirty
                      ? 'bg-gradient-to-r from-cyan-400 via-blue-500 to-indigo-600 text-white hover:brightness-110 ring-2 ring-cyan-400/50 shadow-cyan-500/20'
                      : 'bg-white/15 text-slate-200 hover:bg-white/25 border border-white/20'
                  }`}
                >
                  <Save className="h-4 w-4" />
                  {saving ? 'Saving...' : isDirty ? 'Save Preferences' : 'Preferences Up-to-Date'}
                </button>
              </div>
            </div>
          </div>

          {/* Toast Notification */}
          {saveToast && (
            <div className="mb-6 flex items-center gap-3 rounded-xl border border-emerald-300/80 bg-emerald-50 px-4 py-3.5 text-xs font-semibold text-emerald-900 shadow-md animate-in fade-in slide-in-from-top-2">
              <Check className="h-5 w-5 shrink-0 text-emerald-600" />
              <span>Settings updated successfully! Changes are applied across the entire workspace.</span>
            </div>
          )}

          {/* Top Category Navigation Bar with 2 Clear Rows */}
          <div className="mb-8 rounded-2xl border border-slate-200/90 bg-white p-3 shadow-sm sticky top-4 z-20 backdrop-blur-md bg-white/95 space-y-2.5">
            {/* Row 1: USER & WORKSPACE */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-1 text-[10px] font-extrabold uppercase tracking-widest text-slate-500 bg-slate-100 rounded-lg shrink-0">
                USER & WORKSPACE
              </span>
              <div className="flex flex-wrap items-center gap-1.5 flex-1">
                {userTabs.map(({ id, label, icon: Icon }) => {
                  const isActive = activeTab === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setActiveTab(id)}
                      className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition-all ${
                        isActive
                          ? 'bg-slate-900 text-white shadow-md shadow-slate-900/10 ring-1 ring-slate-800'
                          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 border border-transparent'
                      }`}
                    >
                      <Icon className={`h-4 w-4 ${isActive ? 'text-cyan-400' : 'text-slate-400'}`} />
                      <span>{label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="border-t border-slate-100" />

            {/* Row 2: SYSTEM & GOVERNANCE */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-1 text-[10px] font-extrabold uppercase tracking-widest text-blue-700 bg-blue-50 border border-blue-100 rounded-lg shrink-0">
                SYSTEM & GOVERNANCE
              </span>
              <div className="flex flex-wrap items-center gap-1.5 flex-1">
                {systemTabs.map(({ id, label, icon: Icon }) => {
                  const isActive = activeTab === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setActiveTab(id)}
                      className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition-all ${
                        isActive
                          ? 'bg-slate-900 text-white shadow-md shadow-slate-900/10 ring-1 ring-slate-800'
                          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 border border-transparent'
                      }`}
                    >
                      <Icon className={`h-4 w-4 ${isActive ? 'text-cyan-400' : 'text-slate-400'}`} />
                      <span>{label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Active Content Section */}
          <div className="w-full">
            {loading ? (
              <div className="flex h-72 items-center justify-center rounded-2xl border border-slate-200/90 bg-white shadow-sm">
                <div className="flex items-center gap-3 text-xs text-slate-500 font-medium">
                  <div className="h-5 w-5 rounded-full border-2 border-blue-600 border-t-transparent animate-spin" />
                  Retrieving workspace configuration...
                </div>
              </div>
            ) : currentSettings ? (
              <div>
                {activeTab === 'account' && (
                  <AccountSection user={user} onUpdateProfile={handleUpdateProfile} />
                )}

                {activeTab === 'appearance' && (
                  <AppearanceSection
                    theme={currentSettings.theme}
                    density={currentSettings.density}
                    reduceMotion={currentSettings.reduceMotion}
                    onChangeTheme={(theme: ThemeMode) => handleUpdateSettings({ theme })}
                    onChangeDensity={(density: InterfaceDensity) => handleUpdateSettings({ density })}
                    onToggleReduceMotion={(reduceMotion: boolean) => handleUpdateSettings({ reduceMotion })}
                  />
                )}

                {activeTab === 'analysis' && (
                  <AnalysisPreferencesSection
                    preferences={currentSettings.analysis}
                    onUpdate={handleUpdateAnalysis}
                  />
                )}

                {activeTab === 'evidence' && (
                  <EvidencePreferencesSection
                    preferences={currentSettings.evidence}
                    onUpdate={handleUpdateEvidence}
                  />
                )}

                {activeTab === 'notifications' && (
                  <NotificationsSection
                    preferences={currentSettings.notifications}
                    onUpdate={handleUpdateNotifications}
                  />
                )}

                {activeTab === 'system' && (
                  <SystemStatusSection
                    status={systemStatus}
                    loading={systemLoading}
                    error={systemError}
                    onRefresh={loadSystemDiagnostics}
                  />
                )}

                {activeTab === 'security' && (
                  <SecuritySection session={sessionInfo} />
                )}
              </div>
            ) : null}
          </div>
        </main>
      </div>
    </div>
  );
}
