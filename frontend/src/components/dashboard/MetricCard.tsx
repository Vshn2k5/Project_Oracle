import type { LucideIcon } from 'lucide-react';
export function MetricCard({ title, value, icon: Icon, trend, trendLabel, unavailableLabel, isLoading }: {
  title: string; value?: number | null; icon: LucideIcon; trend?: string; trendLabel?: string; unavailableLabel?: string; isLoading: boolean;
}) {
  const isUnavailable = !isLoading && value === null;
  return (
    <article className="group relative min-w-0 overflow-hidden rounded-2xl border border-blue-200 bg-[#fcfdff] p-4 shadow-[0_10px_24px_-14px_rgba(15,23,42,0.26),0_3px_8px_-5px_rgba(15,23,42,0.14)] transition-all duration-200 hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-[0_14px_28px_-12px_rgba(15,23,42,0.28),0_5px_10px_-5px_rgba(15,23,42,0.16)] sm:p-5">
      <div className="mb-5 flex items-start justify-between gap-3">
        <p className="text-xs font-semibold leading-5 text-slate-600">{title}</p>
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-blue-100 bg-gradient-to-br from-blue-50 to-cyan-50 text-blue-700 transition-colors group-hover:border-blue-200 group-hover:from-blue-100 group-hover:to-cyan-100">
          <Icon size={19} aria-hidden="true" />
        </div>
      </div>
      <div className="flex min-h-9 items-baseline gap-2">
        {isLoading
          ? <div className="h-8 w-20 animate-pulse rounded-lg bg-slate-100" />
          : isUnavailable
            ? <p className="text-xl font-bold leading-none tracking-tight text-slate-500">Unavailable</p>
            : <p className="text-3xl font-bold leading-none tracking-tight text-slate-950">{value?.toLocaleString() ?? '—'}</p>}
      </div>
      {!isLoading && value !== undefined && value !== null && (trend || trendLabel) && <p className="mt-2 text-[11px] text-slate-500">{trend && <span className={trend.startsWith('-') ? 'font-bold text-rose-600' : 'font-bold text-emerald-700'}>{trend} </span>}{trendLabel}</p>}
      {isUnavailable && <p className="mt-2 text-[11px] text-amber-700">{unavailableLabel || 'Requires multi-agent backend'}</p>}
      {(isLoading || value === undefined) && <p className="mt-2 text-[11px] text-slate-500">{isLoading ? 'Loading your workspace data' : 'Awaiting dashboard data'}</p>}
    </article>
  );
}
