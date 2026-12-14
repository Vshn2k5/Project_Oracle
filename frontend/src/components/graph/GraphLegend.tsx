import { getAllEntityTypeConfigs } from './entityTypeConfig';

/* ──────────────────────────────────────────────────────────────────────────────
 *  GraphLegend — compact type legend strip at the bottom of the graph canvas.
 * ────────────────────────────────────────────────────────────────────────────── */

export function GraphLegend() {
  const types = getAllEntityTypeConfigs();

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg border border-slate-200/80 bg-white/90 px-4 py-2 text-[10px] font-medium text-slate-600 shadow-sm backdrop-blur-sm">
      {types.map(({ type, config }) => {
        const Icon = config.icon;
        return (
          <span key={type} className="inline-flex items-center gap-1.5">
            <span
              className="flex h-4 w-4 items-center justify-center rounded"
              style={{ backgroundColor: config.bgLight }}
            >
              <Icon size={10} style={{ color: config.color }} aria-hidden="true" />
            </span>
            {config.label}
          </span>
        );
      })}
    </div>
  );
}
