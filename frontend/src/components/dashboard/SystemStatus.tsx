import { CheckCircle2, CircleAlert, CircleX, LoaderCircle } from 'lucide-react';
import type { ServiceState, SystemStatus as SystemStatusData } from '../../types/dashboard';

const labels: Record<keyof SystemStatusData, string> = {
  documentProcessing: 'Document Processing', knowledgeGraph: 'Knowledge Graph', retrievalServices: 'Retrieval Services', aiAgents: 'AI Agents', verificationEngine: 'Verification Engine',
};
const presentation: Record<ServiceState, { text: string; style: string; icon: typeof CheckCircle2 }> = {
  operational: { text: 'Operational', style: 'text-emerald-800 bg-emerald-50', icon: CheckCircle2 },
  degraded: { text: 'Degraded', style: 'text-amber-800 bg-amber-50', icon: CircleAlert },
  unavailable: { text: 'Unavailable', style: 'text-rose-800 bg-rose-50', icon: CircleX },
  processing: { text: 'Processing', style: 'text-blue-800 bg-blue-50', icon: LoaderCircle },
};

export function SystemStatus({ data, isLoading }: { data?: SystemStatusData; isLoading: boolean }) {
  return <section className="rounded-2xl border border-blue-200 bg-[#fcfdff] p-5 shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)] sm:p-6">
    <div className="mb-5"><p className="text-[10px] font-bold uppercase tracking-[0.16em] text-emerald-800">Service Health</p><h3 className="mt-1 text-lg font-bold text-slate-900">System Status</h3></div>
    <ul className="space-y-3.5">{Object.entries(labels).map(([key, label]) => {
      const state = data?.[key as keyof SystemStatusData];
      const item = state ? presentation[state] : undefined;
      const Icon = item?.icon;
      return <li key={key} className="flex items-center justify-between gap-2 text-xs"><span className="text-[11px] font-medium leading-4 text-slate-700 sm:text-xs">{label}</span>
        {isLoading ? <span className="h-5 w-20 animate-pulse rounded-full bg-slate-100" /> : item && Icon ? <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-[9px] font-semibold ${item.style}`}><Icon size={12} className={state === 'processing' ? 'animate-spin' : ''} />{item.text}</span> : <span className="text-[10px] text-slate-500">Status unavailable</span>}
      </li>;
    })}</ul>
    {data && <p className="mt-5 border-t border-slate-100 pt-3 text-[10px] leading-4 text-slate-500">Service indicators supplied by the backend.</p>}
  </section>;
}
