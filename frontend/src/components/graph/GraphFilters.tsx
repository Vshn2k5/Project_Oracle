import { SlidersHorizontal, X } from 'lucide-react';
import { getAllEntityTypeConfigs } from './entityTypeConfig';
import type { GraphEntity, GraphRelationship } from '../../types/graph';

/* ──────────────────────────────────────────────────────────────────────────────
 *  GraphFilters — left panel with entity type and relationship type filters.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  entities: GraphEntity[];
  relationships: GraphRelationship[];
  enabledEntityTypes: Set<string>;
  enabledRelTypes: Set<string>;
  onToggleEntityType: (type: string) => void;
  onToggleRelType: (type: string) => void;
  onSelectAllEntityTypes: () => void;
  onClearEntityTypes: () => void;
  onSelectAllRelTypes: () => void;
  onClearRelTypes: () => void;
  open: boolean;
  onClose: () => void;
}

export function GraphFilters({
  entities, relationships,
  enabledEntityTypes, enabledRelTypes,
  onToggleEntityType, onToggleRelType,
  onSelectAllEntityTypes, onClearEntityTypes,
  onSelectAllRelTypes, onClearRelTypes,
  open, onClose,
}: Props) {
  // Compute counts
  const entityTypeCounts = new Map<string, number>();
  for (const e of entities) entityTypeCounts.set(e.type, (entityTypeCounts.get(e.type) ?? 0) + 1);
  const relTypeCounts = new Map<string, number>();
  for (const r of relationships) relTypeCounts.set(r.type, (relTypeCounts.get(r.type) ?? 0) + 1);

  const allTypeConfigs = getAllEntityTypeConfigs();
  const relTypes = [...relTypeCounts.entries()].sort((a, b) => b[1] - a[1]);

  return (
    <>
      {/* Mobile overlay */}
      {open && <button className="fixed inset-0 z-30 bg-slate-950/40 lg:hidden" onClick={onClose} aria-label="Close filters" />}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[280px] flex-col overflow-y-auto border-r border-blue-100 bg-[#fbfdff] shadow-[0_16px_32px_-12px_rgba(15,23,42,0.2)] transition-transform lg:static lg:z-auto lg:h-full lg:w-full lg:border-r-0 lg:translate-x-0 lg:shadow-[0_10px_24px_-14px_rgba(15,23,42,0.26),0_3px_8px_-5px_rgba(15,23,42,0.14)] ${open ? 'translate-x-0' : '-translate-x-full'}`}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-blue-100 bg-[#f2f6fb] px-4 py-3">
          <div className="flex items-center gap-2">
            <SlidersHorizontal size={15} className="text-slate-500" />
            <h2 className="text-sm font-bold text-slate-900">Filter the map</h2>
          </div>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:text-slate-600 lg:hidden" aria-label="Close filters">
            <X size={16} />
          </button>
        </div>

        {/* Entity types */}
        <div className="border-b border-blue-100/80 bg-white/70 px-4 py-3">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-600">What to show</h3>
            <div className="flex gap-2">
              <button onClick={onSelectAllEntityTypes} className="text-[10px] font-semibold text-blue-600 hover:underline">Select All</button>
              <button onClick={onClearEntityTypes} className="text-[10px] font-semibold text-slate-400 hover:text-slate-600 hover:underline">Clear</button>
            </div>
          </div>
          <div className="space-y-0.5">
            {allTypeConfigs.map(({ type, config }) => {
              const count = entityTypeCounts.get(type) ?? 0;
              const Icon = config.icon;
              const checked = enabledEntityTypes.has(type);
              return (
                <label key={type} className="flex cursor-pointer items-center gap-2.5 rounded-lg px-2 py-1.5 transition-colors hover:bg-slate-50">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleEntityType(type)}
                    className="h-3.5 w-3.5 rounded border-slate-300 text-blue-600 focus:ring-2 focus:ring-blue-500"
                  />
                  <span className="flex h-5 w-5 items-center justify-center rounded" style={{ backgroundColor: config.bgLight }}>
                    <Icon size={11} style={{ color: config.color }} aria-hidden="true" />
                  </span>
                  <span className="flex-1 text-xs font-medium text-slate-700">{config.label}</span>
                  <span className="text-[10px] tabular-nums text-slate-400">{count}</span>
                </label>
              );
            })}
          </div>
        </div>

        {/* Relationship types */}
        <div className="px-4 py-3">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-600">Connection types</h3>
            <div className="flex gap-2">
              <button onClick={onSelectAllRelTypes} className="text-[10px] font-semibold text-blue-600 hover:underline">Select All</button>
              <button onClick={onClearRelTypes} className="text-[10px] font-semibold text-slate-400 hover:text-slate-600 hover:underline">Clear</button>
            </div>
          </div>
          <div className="space-y-0.5">
            {relTypes.map(([relType, count]) => {
              const checked = enabledRelTypes.has(relType);
              return (
                <label key={relType} className="flex cursor-pointer items-center gap-2.5 rounded-lg px-2 py-1.5 transition-colors hover:bg-slate-50">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleRelType(relType)}
                    className="h-3.5 w-3.5 rounded border-slate-300 text-blue-600 focus:ring-2 focus:ring-blue-500"
                  />
                  <span className="flex h-5 w-5 items-center justify-center rounded bg-slate-100">
                    <span className="text-[8px] font-bold text-slate-500">→</span>
                  </span>
                  <span className="flex-1 text-xs font-medium text-slate-700">{relType.replace(/_/g, ' ')}</span>
                  <span className="text-[10px] tabular-nums text-slate-400">{count}</span>
                </label>
              );
            })}
          </div>
        </div>
      </aside>
    </>
  );
}
