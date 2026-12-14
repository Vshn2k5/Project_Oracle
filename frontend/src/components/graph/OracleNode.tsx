import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';
import { getEntityTypeConfig } from './entityTypeConfig';

/* ──────────────────────────────────────────────────────────────────────────────
 *  Custom React Flow node for a Knowledge Graph entity.
 *
 *  Shows an icon, label, and type badge — color + icon + label provide
 *  triple-redundancy for accessibility (never rely on color alone).
 * ────────────────────────────────────────────────────────────────────────────── */

export interface OracleNodeData {
  label: string;
  entityType: string;
  entityId: string;
  selected?: boolean;
  highlighted?: boolean;
  dimmed?: boolean;
}

function OracleNodeInner({ data }: NodeProps) {
  const d = data as unknown as OracleNodeData;
  const config = getEntityTypeConfig(d.entityType);
  const Icon = config.icon;

  const isActive = d.selected || d.highlighted;
  const opacity = d.dimmed ? 'opacity-30' : 'opacity-100';

  return (
    <div
      className={`group relative flex items-center gap-2.5 rounded-lg border bg-white px-3 py-2.5 shadow-sm transition-all duration-200 hover:shadow-md ${opacity}`}
      style={{
        borderColor: isActive ? config.color : '#e2e8f0',
        minWidth: 150,
        maxWidth: 220,
        ...(isActive ? { boxShadow: `0 0 0 2px ${config.color}25, 0 2px 8px rgba(0,0,0,0.08)` } : {}),
      }}
    >
      <Handle type="target" position={Position.Left} className="!-left-1.5 !h-2.5 !w-2.5 !min-w-0 !rounded-full !border-2 !border-white" style={{ background: config.color }} />
      <Handle type="source" position={Position.Right} className="!-right-1.5 !h-2.5 !w-2.5 !min-w-0 !rounded-full !border-2 !border-white" style={{ background: config.color }} />

      {/* Left accent bar */}
      <div
        className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r-full"
        style={{ backgroundColor: config.color }}
      />

      {/* Icon box */}
      <div
        className="ml-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-slate-100"
        style={{ backgroundColor: config.bgLight }}
      >
        <Icon size={14} style={{ color: config.color }} aria-hidden="true" />
      </div>

      {/* Text block */}
      <div className="min-w-0 flex-1">
        <p className="truncate text-xs font-semibold leading-tight text-slate-900" title={d.label}>
          {d.label}
        </p>
        <div className="mt-1 flex items-center gap-1">
          <span
            className="inline-block rounded px-1.5 py-0.2 text-[9px] font-bold uppercase tracking-wider text-slate-600"
            style={{ backgroundColor: `${config.color}12`, color: config.color }}
          >
            {config.label}
          </span>
        </div>
      </div>
    </div>
  );
}

export const OracleNode = memo(OracleNodeInner);
