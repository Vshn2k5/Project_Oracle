import { Activity, ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { DashboardActivity as DashboardActivityItem } from '../../types/dashboard';

export function RecentActivity({ items, isLoading, hasError }: { items: DashboardActivityItem[]; isLoading: boolean; hasError: boolean }) {
  return <section className="rounded-2xl border border-blue-200 bg-[#fcfdff] p-5 shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
    <div className="mb-5 flex items-start justify-between gap-2">
      <div><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-violet-800">Workspace</p><h3 className="mt-1 text-lg font-bold text-slate-900">Recent Activity</h3><p className="mt-1 text-xs text-slate-500">Your latest workspace updates</p></div>
      <Link to="/history" className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1.5 text-[11px] font-semibold text-blue-700 transition-colors hover:bg-blue-50 hover:text-blue-900">View all <ArrowRight size={13} /></Link>
    </div>
    {isLoading ? <div className="space-y-4 py-2">{[0, 1, 2, 3].map((item) => <div key={item} className="flex animate-pulse items-center gap-3"><span className="h-6 w-6 rounded-full bg-slate-100" /><span className="h-7 flex-1 rounded bg-slate-100" /></div>)}</div>
      : hasError ? <p role="status" className="rounded-lg bg-rose-50 p-4 text-center text-xs text-rose-800">Activity is unavailable until dashboard data can be loaded.</p>
      : items.length ? <ol className="relative space-y-4 before:absolute before:bottom-3 before:left-[13px] before:top-3 before:w-px before:bg-slate-200">
        {items.map((item) => <li key={item.id} className="relative flex items-start gap-3">
          <span className="relative z-10 flex h-[27px] w-[27px] shrink-0 items-center justify-center rounded-full bg-blue-50 text-blue-700 ring-4 ring-white"><Activity size={14} /></span>
          <span className="min-w-0 flex-1 pt-0.5"><span className="block text-xs font-semibold leading-4 text-slate-800">{item.label}</span><span className="mt-0.5 block text-[11px] leading-4 text-slate-500">{item.detail}</span></span>
          <time className="shrink-0 pt-1 text-[10px] text-slate-500">{item.occurredAt}</time>
        </li>)}
      </ol>
      : <div className="flex min-h-40 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50 px-4 text-center">
        <Activity size={21} className="mb-2 text-slate-400" />
        <p className="text-xs font-semibold text-slate-700">No recent activity</p>
        <p className="mt-1 max-w-xs text-[11px] leading-relaxed text-slate-500">Workspace updates will appear here as you work.</p>
      </div>}
  </section>;
}
