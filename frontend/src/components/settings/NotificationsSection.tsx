import React from 'react';
import { Bell, Mail, AlertTriangle, FileCheck, CheckCircle2, ShieldAlert, Radio } from 'lucide-react';
import type { NotificationPreferences } from '../../types/settings';

interface NotificationsSectionProps {
  preferences: NotificationPreferences;
  onUpdate: (updates: Partial<NotificationPreferences>) => void;
}

export const NotificationsSection: React.FC<NotificationsSectionProps> = ({
  preferences,
  onUpdate,
}) => {
  const activityGroups: {
    category: string;
    items: { key: keyof NotificationPreferences; label: string; desc: string; icon: React.FC<{ className?: string }>; severe?: boolean }[];
  }[] = [
    {
      category: 'DECISION ANALYSIS ALERTS',
      items: [
        {
          key: 'analysisCompleted',
          label: 'Decision Analysis Completed',
          desc: 'Notify when a multi-agent decision support query finishes processing.',
          icon: CheckCircle2,
        },
        {
          key: 'analysisRequiresReview',
          label: 'Human Planner Review Required',
          desc: 'Alert when evidence confidence is under threshold or regulatory conflict exists.',
          icon: AlertTriangle,
          severe: true,
        },
        {
          key: 'conflictingEvidence',
          label: 'Conflicting Evidence Detected',
          desc: 'Alert when contradictory engineering data or policy directives are identified across plans.',
          icon: ShieldAlert,
          severe: true,
        },
      ],
    },
    {
      category: 'DOCUMENT & KNOWLEDGE BASE INGESTION',
      items: [
        {
          key: 'documentProcessingCompleted',
          label: 'Document Ingestion Succeeded',
          desc: 'Notify when uploaded flood plan documents are fully vectorised and indexed into Neo4j.',
          icon: FileCheck,
        },
        {
          key: 'documentProcessingFailed',
          label: 'Document Processing Failure',
          desc: 'Alert if OCR extraction, table parsing, or entity node extraction fails.',
          icon: AlertTriangle,
          severe: true,
        },
        {
          key: 'knowledgeBaseUpdates',
          label: 'Knowledge Base Synchronization',
          desc: 'Receive notification when new municipal master plans or spatial data are ingested.',
          icon: Bell,
        },
      ],
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200/80 pb-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Bell className="h-5 w-5 text-blue-600" />
          Notification Rules & Delivery Channels
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Configure real-time alerts, critical decision threshold notifications, and email summaries.
        </p>
      </div>

      {/* Delivery Channels */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
        <h4 className="text-sm font-bold text-slate-900 mb-1 flex items-center gap-2">
          <Radio className="h-4 w-4 text-slate-600" />
          Notification Delivery Channels
        </h4>
        <p className="text-xs text-slate-500 mb-4">
          Select how system notifications and critical alerts are delivered.
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="flex items-center justify-between rounded-2xl border border-slate-200 p-4 bg-slate-50/50">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-white shadow-md shadow-blue-600/20">
                <Bell className="h-5 w-5" />
              </div>
              <div>
                <p className="text-xs font-bold text-slate-900">In-App Alerts & Bell Badge</p>
                <p className="text-[11px] text-slate-500">Real-time banners & header count.</p>
              </div>
            </div>
            <label className="relative inline-flex items-center cursor-pointer shrink-0">
              <input
                type="checkbox"
                checked={preferences.deliveryInApp}
                onChange={(e) => onUpdate({ deliveryInApp: e.target.checked })}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
            </label>
          </div>

          <div className="flex items-center justify-between rounded-2xl border border-slate-200 p-4 bg-slate-50/50">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-800 text-white shadow-md shadow-slate-900/10">
                <Mail className="h-5 w-5" />
              </div>
              <div>
                <p className="text-xs font-bold text-slate-900">Email Digest Reports</p>
                <p className="text-[11px] text-slate-500">Daily or immediate critical alerts to email.</p>
              </div>
            </div>
            <label className="relative inline-flex items-center cursor-pointer shrink-0">
              <input
                type="checkbox"
                checked={preferences.deliveryEmail}
                onChange={(e) => onUpdate({ deliveryEmail: e.target.checked })}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
            </label>
          </div>
        </div>
      </div>

      {/* System Event Trigger Groups */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-6">
        {activityGroups.map((group) => (
          <div key={group.category} className="space-y-4">
            <p className="text-[10px] font-extrabold tracking-widest text-slate-400 uppercase">
              {group.category}
            </p>
            <div className="space-y-3">
              {group.items.map(({ key, label, desc, icon: Icon, severe }) => {
                const isChecked = Boolean(preferences[key]);
                return (
                  <div key={key} className="flex items-center justify-between gap-4 p-3.5 rounded-xl border border-slate-100 bg-slate-50/50 hover:bg-slate-50 transition-colors">
                    <div className="flex items-start gap-3">
                      <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl mt-0.5 ${
                        severe
                          ? isChecked ? 'bg-amber-100 text-amber-700' : 'bg-slate-100 text-slate-400'
                          : isChecked ? 'bg-blue-50 text-blue-600' : 'bg-slate-100 text-slate-400'
                      }`}>
                        <Icon className="h-4 w-4" />
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <p className="text-xs font-bold text-slate-900">{label}</p>
                          {severe && (
                            <span className="px-1.5 py-0.5 text-[9px] font-bold text-amber-800 bg-amber-100 rounded">
                              High Priority
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] text-slate-500 mt-0.5">{desc}</p>
                      </div>
                    </div>

                    <label className="relative inline-flex items-center cursor-pointer shrink-0">
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={(e) => onUpdate({ [key]: e.target.checked })}
                        className="sr-only peer"
                      />
                      <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
                    </label>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
