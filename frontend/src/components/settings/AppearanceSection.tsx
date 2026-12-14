import React from 'react';
import { Sun, Moon, Laptop, Sliders, Eye, Check } from 'lucide-react';
import type { ThemeMode, InterfaceDensity } from '../../types/settings';

interface AppearanceSectionProps {
  theme: ThemeMode;
  density: InterfaceDensity;
  reduceMotion: boolean;
  onChangeTheme: (mode: ThemeMode) => void;
  onChangeDensity: (density: InterfaceDensity) => void;
  onToggleReduceMotion: (enabled: boolean) => void;
}

export const AppearanceSection: React.FC<AppearanceSectionProps> = ({
  theme,
  density,
  reduceMotion,
  onChangeTheme,
  onChangeDensity,
  onToggleReduceMotion,
}) => {
  const themes: {
    id: ThemeMode;
    label: string;
    icon: React.FC<{ className?: string }>;
    desc: string;
    previewBg: string;
    previewBar: string;
    previewCard: string;
  }[] = [
    {
      id: 'light',
      label: 'Light Workspace (Default)',
      icon: Sun,
      desc: 'High-contrast light interface optimized for daytime planning and document inspection.',
      previewBg: 'bg-slate-100',
      previewBar: 'bg-slate-800',
      previewCard: 'bg-white border-slate-200',
    },
    {
      id: 'dark',
      label: 'Dark Mode (Experimental)',
      icon: Moon,
      desc: 'Deep dark workspace designed to reduce eye fatigue during extended operations.',
      previewBg: 'bg-slate-950',
      previewBar: 'bg-slate-900 border-slate-800',
      previewCard: 'bg-slate-900 border-slate-800',
    },
    {
      id: 'system',
      label: 'System Match',
      icon: Laptop,
      desc: 'Automatically switch between Light and Dark mode based on OS preferences.',
      previewBg: 'bg-gradient-to-r from-slate-100 to-slate-950',
      previewBar: 'bg-slate-800',
      previewCard: 'bg-white/90 border-slate-300',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-200/80 pb-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Sun className="h-5 w-5 text-blue-600" />
          Appearance & Theme Options
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Customize workspace visual style, UI density, and interface animation preferences.
        </p>
      </div>

      {/* Theme Cards with UI Wireframe Previews */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
        <h4 className="text-sm font-bold text-slate-900 mb-1">Theme Palette</h4>
        <p className="text-xs text-slate-500 mb-5">
          Select your visual theme preference for Oracle decision screens and knowledge graphs.
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {themes.map(({ id, label, icon: Icon, desc, previewBg, previewBar, previewCard }) => {
            const isSelected = theme === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => onChangeTheme(id)}
                className={`relative flex flex-col justify-between rounded-2xl border p-4 text-left transition-all ${
                  isSelected
                    ? 'border-blue-600 bg-blue-50/30 ring-2 ring-blue-600/20 shadow-md'
                    : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50/50'
                }`}
              >
                {/* Visual Wireframe Preview Box */}
                <div className={`mb-3.5 h-24 w-full rounded-xl border ${previewBg} p-2 flex flex-col justify-between overflow-hidden relative shadow-inner`}>
                  <div className={`h-3.5 w-full rounded-md ${previewBar} flex items-center px-1.5 justify-between`}>
                    <div className="flex gap-1">
                      <span className="h-1.5 w-1.5 rounded-full bg-rose-400" />
                      <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                    </div>
                    <div className="h-1.5 w-12 rounded bg-white/20" />
                  </div>
                  <div className="flex gap-1.5 h-full pt-1.5">
                    <div className="w-1/3 h-full rounded bg-white/10" />
                    <div className={`flex-1 h-full rounded-lg border ${previewCard} p-1 space-y-1`}>
                      <div className="h-2 w-3/4 rounded bg-blue-500/40" />
                      <div className="h-1.5 w-full rounded bg-slate-400/20" />
                      <div className="h-1.5 w-2/3 rounded bg-slate-400/20" />
                    </div>
                  </div>
                </div>

                {/* Card Title & Desc */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                      <Icon className={`h-4 w-4 ${isSelected ? 'text-blue-600' : 'text-slate-500'}`} />
                      {label}
                    </span>
                    {isSelected && (
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-blue-600 text-white">
                        <Check className="h-3 w-3" />
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-500 leading-relaxed">{desc}</p>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Density & Layout Controls */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-6">
        <div>
          <h4 className="text-sm font-bold text-slate-900 mb-1 flex items-center gap-2">
            <Sliders className="h-4 w-4 text-slate-600" />
            Interface Layout Density
          </h4>
          <p className="text-xs text-slate-500 mb-4">
            Adjust component margins, table padding, and graph card spacing across the application.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 max-w-2xl">
            <button
              type="button"
              onClick={() => onChangeDensity('comfortable')}
              className={`rounded-2xl border p-4 text-left transition-all ${
                density === 'comfortable'
                  ? 'border-blue-600 bg-blue-50/40 ring-2 ring-blue-600/20 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-bold text-slate-900">Comfortable Density (Default)</p>
                {density === 'comfortable' && <span className="h-2 w-2 rounded-full bg-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500">Standard spacing, generous line-height for reading policy reports.</p>
            </button>

            <button
              type="button"
              onClick={() => onChangeDensity('compact')}
              className={`rounded-2xl border p-4 text-left transition-all ${
                density === 'compact'
                  ? 'border-blue-600 bg-blue-50/40 ring-2 ring-blue-600/20 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <p className="text-xs font-bold text-slate-900">Compact Density</p>
                {density === 'compact' && <span className="h-2 w-2 rounded-full bg-blue-600" />}
              </div>
              <p className="text-[11px] text-slate-500">Tight spacing to maximize visible rows in evidence tables & graph views.</p>
            </button>
          </div>
        </div>

        {/* Motion Preference Toggle */}
        <div className="border-t border-slate-100 pt-5 flex items-center justify-between">
          <div className="pr-4">
            <p className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
              <Eye className="h-4 w-4 text-slate-600" />
              Reduce Visual Motion
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Disable decorative animations, smooth graph physics transitions, and modal fade-ins.
            </p>
          </div>

          <label className="relative inline-flex items-center cursor-pointer shrink-0">
            <input
              type="checkbox"
              checked={reduceMotion}
              onChange={(e) => onToggleReduceMotion(e.target.checked)}
              className="sr-only peer"
            />
            <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
          </label>
        </div>
      </div>
    </div>
  );
};
