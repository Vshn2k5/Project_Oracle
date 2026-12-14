import React from 'react';
import { Cpu, Layers, ShieldCheck, FileSpreadsheet } from 'lucide-react';
import type { AnalysisPreferences } from '../../types/settings';

interface AnalysisPreferencesSectionProps {
  preferences: AnalysisPreferences;
  onUpdate: (updates: Partial<AnalysisPreferences>) => void;
}

export const AnalysisPreferencesSection: React.FC<AnalysisPreferencesSectionProps> = ({
  preferences,
  onUpdate,
}) => {
  const toggleItems: { key: keyof AnalysisPreferences; label: string; desc: string; category: string }[] = [
    {
      key: 'showAgentFindings',
      label: 'Specialist Agent Breakdowns',
      desc: 'Show individual agent outputs (Hydrology, Infrastructure, Regulatory, Risk Evaluation).',
      category: 'AGENT SYNTHESIS',
    },
    {
      key: 'showSupportingFactors',
      label: 'Supporting Hydro-Engineering Factors',
      desc: 'Highlight verified quantitative metrics supporting proposed drainage & reservoir options.',
      category: 'EVIDENCE FACTORS',
    },
    {
      key: 'showConstraints',
      label: 'Institutional Constraints & Hazards',
      desc: 'Display budget limits, environmental hazards, and zoning restrictions.',
      category: 'EVIDENCE FACTORS',
    },
    {
      key: 'showAlternatives',
      label: 'Evaluated Plan Alternatives',
      desc: 'Compare primary recommendations against secondary structural options.',
      category: 'AGENT SYNTHESIS',
    },
    {
      key: 'showGraphContext',
      label: 'Knowledge Graph Context Nodes',
      desc: 'Display spatial and infrastructure entity nodes directly in output panels.',
      category: 'GRAPH INTEGRATION',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200/80 pb-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Cpu className="h-5 w-5 text-blue-600" />
          Analysis Presentation & Layout Rules
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Configure how multi-agent recommendations, risk cards, and graph contexts are rendered in your workspace.
        </p>
      </div>

      {/* Formal Institutional Disclaimer Banner */}
      <div className="rounded-2xl border border-blue-200/90 bg-gradient-to-r from-blue-50/80 to-indigo-50/50 p-5 text-xs text-blue-950 shadow-sm flex items-start gap-3.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-md shadow-blue-600/20">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div className="leading-relaxed">
          <p className="font-bold text-sm text-blue-950">Neuro-Symbolic Reasoning Guarantee</p>
          <p className="text-blue-900/90 mt-1 text-[11px] leading-relaxed">
            These presentation toggles control visual formatting within your browser workspace. They do <strong>NOT</strong> modify Oracle's underlying neuro-symbolic reasoning engine, vector similarity searches, Neo4j graph traversals, or evidence verification standards.
          </p>
        </div>
      </div>

      {/* Style Selection Cards */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-6">
        <div>
          <h4 className="text-sm font-bold text-slate-900 mb-1 flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-slate-600" />
            Executive Summary Format
          </h4>
          <p className="text-xs text-slate-500 mb-4">
            Select the detail depth for decision recommendations rendered on screen.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 max-w-2xl">
            <button
              type="button"
              onClick={() => onUpdate({ recommendationStyle: 'standard' })}
              className={`rounded-2xl border p-4 text-left transition-all ${
                preferences.recommendationStyle === 'standard'
                  ? 'border-blue-600 bg-blue-50/40 ring-2 ring-blue-600/20 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-bold text-slate-900">Standard Overview</p>
                {preferences.recommendationStyle === 'standard' && <span className="h-2 w-2 rounded-full bg-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500">Bullet-point executive summaries for fast decision-making.</p>
            </button>

            <button
              type="button"
              onClick={() => onUpdate({ recommendationStyle: 'detailed' })}
              className={`rounded-2xl border p-4 text-left transition-all ${
                preferences.recommendationStyle === 'detailed'
                  ? 'border-blue-600 bg-blue-50/40 ring-2 ring-blue-600/20 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-bold text-slate-900">Detailed Report (Recommended)</p>
                {preferences.recommendationStyle === 'detailed' && <span className="h-2 w-2 rounded-full bg-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500">Comprehensive multi-agent breakdown with full evidence citations.</p>
            </button>
          </div>
        </div>

        {/* Visibility Toggles */}
        <div className="border-t border-slate-100 pt-6">
          <h4 className="text-sm font-bold text-slate-900 mb-1 flex items-center gap-2">
            <Layers className="h-4 w-4 text-slate-600" />
            Visible Analysis Sections
          </h4>
          <p className="text-xs text-slate-500 mb-5">
            Toggle which components appear by default when opening decision analysis records.
          </p>

          <div className="space-y-4 divide-y divide-slate-100">
            {toggleItems.map(({ key, label, desc, category }) => {
              const isChecked = Boolean(preferences[key]);
              return (
                <div key={key} className="pt-4 first:pt-0 flex items-center justify-between gap-4">
                  <div className="pr-4">
                    <span className="inline-block px-2 py-0.5 text-[9px] font-extrabold uppercase tracking-wider text-slate-400 bg-slate-100 rounded-md mb-1">
                      {category}
                    </span>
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
