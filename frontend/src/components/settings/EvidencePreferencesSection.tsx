import React from 'react';
import { FileSearch, ShieldCheck, FileText } from 'lucide-react';
import type { EvidencePreferences } from '../../types/settings';

interface EvidencePreferencesSectionProps {
  preferences: EvidencePreferences;
  onUpdate: (updates: Partial<EvidencePreferences>) => void;
}

export const EvidencePreferencesSection: React.FC<EvidencePreferencesSectionProps> = ({
  preferences,
  onUpdate,
}) => {
  const toggleItems: { key: keyof EvidencePreferences; label: string; desc: string }[] = [
    {
      key: 'showSourceDocuments',
      label: 'Referenced Document Titles & Metadata',
      desc: 'Display agency names, document publication years, and file types on evidence badges.',
    },
    {
      key: 'showPageNumbers',
      label: 'Exact Page & Section Line Numbers',
      desc: 'Include precise citations (e.g. Page 42, §4.2) for institutional verification.',
    },
    {
      key: 'showEvidenceExcerpts',
      label: 'Verbatim Extracted Text Snippets',
      desc: 'Show exact OCR/text excerpts alongside synthesized agent findings.',
    },
    {
      key: 'showSourceTrace',
      label: 'Source Ingestion & Provenance Chain',
      desc: 'Display graph node provenance and document ingestion timestamps.',
    },
    {
      key: 'showGraphRelationships',
      label: 'Knowledge Graph Relationships',
      desc: 'Show connected infrastructure nodes (e.g. [Pumping Station 4] --SUPPLIES--> [Zone B]).',
    },
    {
      key: 'showVerificationStatus',
      label: 'Verification Status Stamps',
      desc: 'Show badges for Verified, Partial Match, or Conflicting claims.',
    },
    {
      key: 'enableSourceTraceNavigation',
      label: 'One-Click Deep Linking to PDF Document Reader',
      desc: 'Clicking any citation opens the original source PDF positioned at the exact excerpt page.',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200/80 pb-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <FileSearch className="h-5 w-5 text-blue-600" />
          Evidence & Provenance Display Settings
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Configure citation granularity, document excerpt depth, and source trace deep-linking.
        </p>
      </div>

      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-6">
        {/* Card Format Selector */}
        <div>
          <h4 className="text-sm font-bold text-slate-900 mb-1 flex items-center gap-2">
            <FileText className="h-4 w-4 text-slate-600" />
            Evidence Card Density Format
          </h4>
          <p className="text-xs text-slate-500 mb-4">
            Select default rendering style for citation blocks across Ask Oracle and Analysis History.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 max-w-2xl">
            <button
              type="button"
              onClick={() => onUpdate({ displayMode: 'compact' })}
              className={`rounded-2xl border p-4 text-left transition-all ${
                preferences.displayMode === 'compact'
                  ? 'border-blue-600 bg-blue-50/40 ring-2 ring-blue-600/20 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-bold text-slate-900">Compact Citations</p>
                {preferences.displayMode === 'compact' && <span className="h-2 w-2 rounded-full bg-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500">Minimal inline badges displaying source document title and page reference.</p>
            </button>

            <button
              type="button"
              onClick={() => onUpdate({ displayMode: 'detailed' })}
              className={`rounded-2xl border p-4 text-left transition-all ${
                preferences.displayMode === 'detailed'
                  ? 'border-blue-600 bg-blue-50/40 ring-2 ring-blue-600/20 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-bold text-slate-900">Expanded Cards (Recommended)</p>
                {preferences.displayMode === 'detailed' && <span className="h-2 w-2 rounded-full bg-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500">Full excerpt previews, graph relationship badges, and verification status.</p>
            </button>
          </div>
        </div>

        {/* Feature Toggles */}
        <div className="border-t border-slate-100 pt-6">
          <h4 className="text-sm font-bold text-slate-900 mb-1 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-slate-600" />
            Verification & Deep-Linking Options
          </h4>
          <p className="text-xs text-slate-500 mb-5">
            Enable or disable granular audit metadata in evidence cards.
          </p>

          <div className="space-y-4 divide-y divide-slate-100">
            {toggleItems.map(({ key, label, desc }) => {
              const isChecked = Boolean(preferences[key]);
              return (
                <div key={key} className="pt-4 first:pt-0 flex items-center justify-between gap-4">
                  <div className="pr-4">
                    <p className="text-xs font-bold text-slate-900">{label}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5">{desc}</p>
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
      </div>
    </div>
  );
};
