import { ArrowRight, FileSearch } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { RecentAnalysis, VerificationStatus } from '../../types/dashboard';

const statusLabels: Record<VerificationStatus, string> = {
  verified: 'Verified',
  partially_verified: 'Partially Verified',
  conflicting_evidence: 'Conflicting Evidence',
  insufficient_evidence: 'Insufficient Evidence',
};
const statusStyles: Record<VerificationStatus, string> = {
  verified: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  partially_verified: 'bg-amber-50 text-amber-800 ring-amber-200',
  conflicting_evidence: 'bg-rose-50 text-rose-800 ring-rose-200',
  insufficient_evidence: 'bg-slate-100 text-slate-700 ring-slate-200',
};

export function RecentAnalyses({ items, isLoading, hasError, analysesAvailable = true }: { items: RecentAnalysis[]; isLoading: boolean; hasError: boolean; analysesAvailable?: boolean }) {
  return (
    <section className="overflow-hidden rounded-2xl border border-blue-200 bg-[#fcfdff] shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
      <div className="flex items-center justify-between border-b border-slate-100 bg-gradient-to-r from-white to-slate-50/70 px-5 py-5 sm:px-6">
        <div><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-blue-700">Decision intelligence</p><h3 className="mt-1 text-lg font-bold text-slate-900">Recent Analyses</h3><p className="mt-1 text-xs text-slate-500">Your recent questions and evidence checks</p></div>
        <Link to="/history" className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-2 text-xs font-semibold text-blue-700 transition-colors hover:bg-blue-50 hover:text-blue-900">View all <ArrowRight size={14} /></Link>
      </div>
      {!isLoading && !hasError && items.length > 0 && <div className="hidden grid-cols-[minmax(0,1fr)_100px_130px_75px_60px] gap-3 bg-slate-50 px-5 py-2.5 text-[10px] font-bold uppercase tracking-wide text-slate-500 sm:grid"><span>Question / Analysis</span><span>Date</span><span>Status</span><span>Evidence</span><span>Action</span></div>}
      <div className="divide-y divide-slate-100">
        {isLoading ? Array.from({ length: 4 }, (_, index) => <div key={index} className="flex animate-pulse gap-4 px-5 py-4"><div className="h-4 flex-1 rounded bg-slate-100" /><div className="h-4 w-20 rounded bg-slate-100" /></div>)
          : hasError ? <p role="status" className="px-5 py-8 text-center text-sm text-slate-600">Recent analyses are unavailable until dashboard data can be loaded.</p>
          : items.length ? items.map((item) => (
            <article key={item.id} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 px-5 py-4 sm:grid-cols-[minmax(0,1fr)_100px_130px_75px_60px]">
              <div className="flex min-w-0 items-start gap-2.5">
                <FileSearch size={16} className="mt-0.5 shrink-0 text-blue-600" />
                <Link to={`/history/${encodeURIComponent(item.id)}`} className="line-clamp-2 text-sm font-semibold leading-5 text-slate-800 hover:text-blue-700">{item.question}</Link>
              </div>
              <span className="hidden text-[11px] text-slate-500 sm:block">{item.date}</span>
              <span className={`w-fit rounded-full px-2.5 py-1 text-[10px] font-semibold ring-1 ring-inset ${statusStyles[item.status]}`}>{statusLabels[item.status]}</span>
              <span className="hidden text-[11px] text-slate-600 sm:block">{item.evidenceCount} sources</span>
              <Link to={`/history/${encodeURIComponent(item.id)}`} className="hidden w-fit rounded-lg bg-blue-50 px-3 py-1.5 text-[10px] font-semibold text-blue-700 transition-colors hover:bg-blue-100 sm:inline-flex">View</Link>
              <span className="col-start-1 text-[11px] text-slate-500 sm:hidden">{item.date} <span className="px-1 text-slate-300">·</span> {item.evidenceCount} sources</span>
            </article>
          )) : <div className="px-6 py-12 text-center"><span className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-blue-50 text-blue-700"><FileSearch size={20} /></span><p className="font-semibold text-slate-800">{analysesAvailable ? 'No analyses yet' : 'Decision analysis history unavailable'}</p><p className="mt-1 text-sm text-slate-500">{analysesAvailable ? 'Start your first decision analysis with Ask Oracle.' : 'Multi-agent analysis persistence is inactive while remote LLM inference is frozen. Use Live Evidence Search in Ask Oracle.'}</p><Link to="/ask" className="mt-4 inline-flex rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-blue-800">{analysesAvailable ? 'Start Analysis' : 'Open Evidence Search'}</Link></div>}
      </div>
    </section>
  );
}
