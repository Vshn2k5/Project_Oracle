import { Activity, AlertCircle, AlertTriangle, CheckCircle2, FileQuestion } from 'lucide-react';
import type { AnalysisSummaryStats } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  HistoryStatsCards — summary cards at top of Analysis History.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  stats: AnalysisSummaryStats | null;
  isLoading: boolean;
}

export function HistoryStatsCards({ stats, isLoading }: Props) {
  const cards = [
    {
      label: 'Total Analyses',
      value: stats?.total ?? 0,
      icon: Activity,
      iconColor: 'text-blue-600',
      iconBg: 'bg-blue-50 border-blue-100',
      detail: 'Historical records',
    },
    {
      label: 'Verified',
      value: stats?.verified ?? 0,
      icon: CheckCircle2,
      iconColor: 'text-emerald-600',
      iconBg: 'bg-emerald-50 border-emerald-100',
      detail: 'Fully evidence grounded',
    },
    {
      label: 'Partially Verified',
      value: stats?.partiallyVerified ?? 0,
      icon: AlertTriangle,
      iconColor: 'text-amber-600',
      iconBg: 'bg-amber-50 border-amber-100',
      detail: 'Minor gaps or CRZ constraints',
    },
    {
      label: 'Needs Review',
      value: stats?.needsReview ?? 0,
      icon: FileQuestion,
      iconColor: 'text-purple-600',
      iconBg: 'bg-purple-50 border-purple-100',
      detail: 'Conflicting or low evidence',
    },
    {
      label: 'Failed',
      value: stats?.failed ?? 0,
      icon: AlertCircle,
      iconColor: 'text-rose-600',
      iconBg: 'bg-rose-50 border-rose-100',
      detail: 'Processing error',
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {cards.map(({ label, value, icon: Icon, iconColor, iconBg, detail }) => (
        <div
          key={label}
          className="flex items-center gap-3 rounded-2xl border border-blue-200 bg-gradient-to-br from-white to-[#f3f7fc] p-3.5 shadow-[0_10px_24px_-14px_rgba(15,23,42,0.26),0_3px_8px_-5px_rgba(15,23,42,0.14)] transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-[0_14px_28px_-12px_rgba(15,23,42,0.28),0_5px_10px_-5px_rgba(15,23,42,0.16)]"
        >
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${iconBg} ${iconColor}`}
          >
            <Icon size={18} />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-2xl font-bold leading-none tracking-tight text-slate-950">
              {isLoading ? '...' : value}
            </p>
            <p className="mt-1 truncate text-xs font-semibold text-slate-800">{label}</p>
            <p className="mt-0.5 truncate text-[10px] text-slate-500">{detail}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
