import { Database, GitBranch, RefreshCw } from 'lucide-react';
import type { KnowledgeBaseSummary } from '../../types/dashboard';

function ProgressRow({ label, detail, progress, color }: { label: string; detail: string; progress: number; color: string }) {
  return <div>
    <div className="mb-1.5 flex items-center justify-between gap-2"><span className="text-xs font-medium text-slate-700">{label}</span><span className="text-[11px] text-slate-500">{detail}</span></div>
    <div className="h-1.5 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${color}`} style={{ width: `${Math.max(0, Math.min(100, progress))}%` }} /></div>
  </div>;
}

export function KnowledgeBaseCard({ data, isLoading, hasError }: { data?: KnowledgeBaseSummary; isLoading: boolean; hasError: boolean }) {
  return <section className="rounded-2xl border border-blue-200 bg-[#fcfdff] p-5 shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)] sm:p-6">
    <div className="mb-5 flex items-start justify-between"><div><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-800">Data Health</p><h3 className="mt-1 text-lg font-bold text-slate-900">Knowledge Base</h3></div><div className="rounded-xl bg-cyan-50 p-2.5 text-cyan-800"><Database size={19} /></div></div>
    {isLoading ? <div className="space-y-5">{[0, 1, 2, 3].map((item) => <div key={item} className="animate-pulse"><div className="mb-2 h-3 w-2/3 rounded bg-slate-100" /><div className="h-1.5 rounded bg-slate-100" /></div>)}</div>
      : hasError ? <p role="status" className="rounded-xl bg-rose-50 p-4 text-center text-sm leading-5 text-rose-800">Knowledge Base data is unavailable until the dashboard can be loaded.</p>
      : data && data.documentsProcessed === 0 && data.documentsTotal === 0 && data.graphEntities === 0
        ? <div className="rounded-xl border border-slate-100 bg-slate-50 p-4 text-center"><p className="text-sm font-semibold text-slate-800">Knowledge base is not populated yet.</p><p className="mt-1.5 text-xs leading-5 text-slate-500">Process documents to begin building Oracle&apos;s evidence layer.</p></div>
      : data ? <div className="space-y-4">
        <ProgressRow label="Source Documents" detail={`${data.documentsProcessed} / ${data.documentsTotal} persisted`} progress={data.documentsTotal ? data.documentsProcessed / data.documentsTotal * 100 : 0} color="bg-blue-600" />
        <ProgressRow
          label={data.evidenceVerified !== null && data.evidenceVerified !== undefined ? 'Evidence Verification' : 'Persisted Evidence & Claims'}
          detail={
            data.evidenceVerified !== null && data.evidenceVerified !== undefined
              ? `${data.evidenceVerified} / ${data.evidenceTotal} validated`
              : `${data.evidenceTotal} evidence · ${data.claimsCount ?? 0} claims (verification unrun)`
          }
          progress={
            data.evidenceVerified !== null && data.evidenceVerified !== undefined
              ? (data.evidenceTotal ? (data.evidenceVerified / data.evidenceTotal) * 100 : 0)
              : (data.evidenceTotal > 0 ? 100 : 0)
          }
          color={data.evidenceVerified !== null && data.evidenceVerified !== undefined ? 'bg-emerald-500' : 'bg-cyan-600'}
        />
        <div className="grid grid-cols-2 gap-3 border-t border-slate-100 pt-4">
          <div className="rounded-xl bg-slate-50 p-3"><p className="flex items-center gap-1.5 text-[11px] text-slate-500"><GitBranch size={13} /> Domain Entities</p><p className="mt-1 text-xl font-bold text-slate-900">{data.graphEntities.toLocaleString()}</p><p className="text-[10px] leading-4 text-slate-500">{data.totalNodes !== undefined ? `${data.totalNodes} total graph nodes` : 'entities linked in AuraDB'}</p></div>
          <div className="rounded-xl bg-slate-50 p-3"><p className="flex items-center gap-1.5 text-[11px] text-slate-500"><GitBranch size={13} /> Domain Rels</p><p className="mt-1 text-xl font-bold text-slate-900">{data.graphRelationships.toLocaleString()}</p><p className="text-[10px] leading-4 text-slate-500">{data.totalRelationships !== undefined ? `${data.totalRelationships} total graph rels` : 'entity connections'}</p></div>
        </div>
        <div className="flex items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px]"><span className="flex items-center gap-1.5 font-medium text-slate-600"><RefreshCw size={13} /> Knowledge Base Sync</span><span className="text-right text-slate-500">{data.lastSync || 'Not available'}</span></div>
      </div> : <div className="rounded-lg bg-slate-50 p-4 text-center"><p className="text-sm font-semibold text-slate-800">Knowledge base is not populated yet.</p><p className="mt-1 text-xs text-slate-500">Process documents to begin building Oracle&apos;s evidence layer.</p></div>}
  </section>;
}
