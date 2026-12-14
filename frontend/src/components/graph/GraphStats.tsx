import { Database, GitBranch, Link, Layers } from 'lucide-react';
import type { GraphSummary } from '../../types/graph';

/* ──────────────────────────────────────────────────────────────────────────────
 *  GraphStats — compact statistics strip showing key graph metrics.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  summary: GraphSummary | null;
  isLoading: boolean;
}

const cards = [
  {
    key: 'entities' as const,
    label: 'Entities',
    icon: Database,
    iconColor: 'text-blue-600',
    iconBg: 'bg-blue-50 border-blue-100',
  },
  {
    key: 'relationships' as const,
    label: 'Connections',
    icon: GitBranch,
    iconColor: 'text-sky-600',
    iconBg: 'bg-sky-50 border-sky-100',
  },
  {
    key: 'documents' as const,
    label: 'Source documents',
    icon: Link,
    iconColor: 'text-emerald-600',
    iconBg: 'bg-emerald-50 border-emerald-100',
  },
  {
    key: 'entityTypes' as const,
    label: 'Entity types',
    icon: Layers,
    iconColor: 'text-indigo-600',
    iconBg: 'bg-indigo-50 border-indigo-100',
  },
];

export function GraphStats({ summary, isLoading }: Props) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {cards.map(({ key, label, icon: Icon, iconColor, iconBg }) => (
        <div
          key={key}
          className="flex items-center gap-3.5 rounded-2xl border border-white/70 bg-gradient-to-br from-white to-[#f2f7fc] p-3.5 shadow-[0_10px_24px_-14px_rgba(3,20,40,0.4),0_3px_8px_-5px_rgba(3,20,40,0.2)] transition hover:-translate-y-0.5 hover:shadow-[0_14px_28px_-12px_rgba(3,20,40,0.42),0_5px_10px_-5px_rgba(3,20,40,0.22)]"
        >
          <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${iconBg} ${iconColor}`}>
            <Icon size={20} />
          </div>
          <div className="min-w-0">
            <p className="text-xl font-bold leading-tight text-slate-900">
              {isLoading ? '...' : summary ? summary[key].toLocaleString() : '0'}
            </p>
            <p className="mt-0.5 truncate text-xs text-slate-500">{label}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
