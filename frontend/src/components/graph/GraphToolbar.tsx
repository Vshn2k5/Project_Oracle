import { useState, useRef, useEffect } from 'react';
import { Search, ZoomIn, ZoomOut, Maximize, RotateCcw, Expand, X, LoaderCircle } from 'lucide-react';
import type { GraphSearchResult } from '../../types/graph';
import { getEntityTypeConfig } from './entityTypeConfig';

/* ──────────────────────────────────────────────────────────────────────────────
 *  GraphToolbar — search, zoom controls, depth selector, and graph actions.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  query: string;
  searchResults: GraphSearchResult[];
  isSearching: boolean;
  onSearch: (q: string) => void;
  onClearSearch: () => void;
  onSelectSearchResult: (result: GraphSearchResult) => void;
  hops: number;
  onHopsChange: (h: number) => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitView: () => void;
  onReset: () => void;
  onClearSelection: () => void;
  selectedEntityId: string | null;
  onExpandNeighborhood: () => void;
}

export function GraphToolbar({
  query, searchResults, isSearching,
  onSearch, onClearSearch, onSelectSearchResult,
  hops, onHopsChange,
  onZoomIn, onZoomOut, onFitView, onReset,
  onClearSelection, selectedEntityId, onExpandNeighborhood,
}: Props) {
  const [showResults, setShowResults] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);

  // Close search dropdown on outside click
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (e.target instanceof Node && !searchRef.current?.contains(e.target)) setShowResults(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-blue-100 bg-gradient-to-br from-white to-[#f3f7fc] px-3 py-2 shadow-[0_8px_20px_-12px_rgba(15,23,42,0.24),0_3px_8px_-5px_rgba(15,23,42,0.12)]">
      {/* Search */}
      <div ref={searchRef} className="relative flex-1" style={{ minWidth: 200, maxWidth: 340 }}>
        <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-[#f1f5f9] px-3 py-1.5">
          {isSearching ? <LoaderCircle size={14} className="animate-spin text-blue-500" /> : <Search size={14} className="text-slate-400" />}
          <input
            type="text"
            value={query}
            onChange={(e) => { onSearch(e.target.value); setShowResults(true); }}
            onFocus={() => { if (query.trim()) setShowResults(true); }}
            placeholder="Find an entity by name…"
            className="flex-1 bg-transparent text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none"
            aria-label="Search entities in the knowledge graph"
          />
          {query && (
            <button onClick={() => { onClearSearch(); setShowResults(false); }} className="rounded p-0.5 text-slate-400 hover:text-slate-600" aria-label="Clear search">
              <X size={12} />
            </button>
          )}
        </div>

        {/* Search results dropdown */}
        {showResults && searchResults.length > 0 && (
          <div className="absolute left-0 top-full z-50 mt-1 max-h-64 w-full overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-lg">
            {searchResults.map((result) => {
              const cfg = getEntityTypeConfig(result.type);
              const Icon = cfg.icon;
              return (
                <button
                  key={result.id}
                  type="button"
                  onClick={() => { onSelectSearchResult(result); setShowResults(false); }}
                  className="flex w-full items-center gap-2.5 px-3 py-2 text-left transition-colors hover:bg-slate-50"
                >
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded" style={{ backgroundColor: cfg.bgLight }}>
                    <Icon size={12} style={{ color: cfg.color }} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-semibold text-slate-800">{result.label}</span>
                    <span className="block truncate text-[9px] text-slate-500">{result.type}</span>
                  </span>
                </button>
              );
            })}
          </div>
        )}
        {showResults && query.trim() && !isSearching && searchResults.length === 0 && (
          <div className="absolute left-0 top-full z-50 mt-1 w-full rounded-xl border border-slate-200 bg-white p-4 text-center text-xs text-slate-500 shadow-lg">
            No matching entities found.
          </div>
        )}
      </div>

      {/* Divider */}
      <div className="hidden h-6 w-px bg-slate-200 sm:block" />

      {/* Zoom controls */}
      <div className="flex items-center gap-0.5">
        {[
          { icon: ZoomIn, label: 'Zoom in', handler: onZoomIn },
          { icon: ZoomOut, label: 'Zoom out', handler: onZoomOut },
          { icon: Maximize, label: 'Fit to screen', handler: onFitView },
          { icon: RotateCcw, label: 'Reset view', handler: onReset },
        ].map(({ icon: Icon, label, handler }) => (
          <button key={label} onClick={handler} className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-700" aria-label={label} title={label}>
            <Icon size={15} />
          </button>
        ))}
      </div>

      {/* Divider */}
      <div className="hidden h-6 w-px bg-slate-200 sm:block" />

      {/* Depth selector */}
      <div className="flex items-center gap-1.5">
        <span className="text-[10px] font-semibold text-slate-500">Depth:</span>
        {[1, 2].map((h) => (
          <button
            key={h}
            onClick={() => onHopsChange(h)}
            className={`rounded-md px-2 py-1 text-[10px] font-bold transition-colors ${hops === h ? 'bg-[#12365b] text-white' : 'bg-[#e9f0f7] text-slate-600 hover:bg-[#dce8f4]'}`}
            aria-pressed={hops === h}
            aria-label={`${h} hop depth`}
          >
            {h}
          </button>
        ))}
      </div>

      {/* Divider */}
      <div className="hidden h-6 w-px bg-slate-200 sm:block" />

      {/* Expand */}
      {selectedEntityId && (
        <button
          onClick={onExpandNeighborhood}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-50 px-2.5 py-1.5 text-[10px] font-semibold text-blue-700 transition-colors hover:bg-blue-100"
          title="Expand selected entity's neighborhood"
        >
          <Expand size={12} /> Expand
        </button>
      )}

      {/* Clear selection */}
      {selectedEntityId && (
        <button
          onClick={onClearSelection}
          className="rounded-lg px-2.5 py-1.5 text-[10px] font-semibold text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-700"
        >
          Clear Selection
        </button>
      )}
    </div>
  );
}
