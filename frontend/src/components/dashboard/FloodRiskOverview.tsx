import { Map, MapPin } from 'lucide-react';
import { useState } from 'react';
import type { DashboardOverview } from '../../types/dashboard';

export function FloodRiskOverview({ data }: { data?: DashboardOverview['floodRisk'] }) {
  const [failedImageUrl, setFailedImageUrl] = useState<string | null>(null);
  const imageError = Boolean(data?.mapImageUrl && failedImageUrl === data.mapImageUrl);
  return <section className="overflow-hidden rounded-2xl border border-blue-200 bg-[#fcfdff] shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
    <div className="flex items-center justify-between gap-3 px-5 py-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-700"><Map size={19} /></span>
        <div className="min-w-0"><h3 className="truncate text-base font-bold text-slate-900">Flood Risk Overview</h3><p className="truncate text-xs text-slate-500">Flood zones and critical infrastructure</p></div>
      </div>
      <span className="hidden shrink-0 rounded-full bg-slate-100 px-2.5 py-1 text-[10px] font-semibold text-slate-600 sm:inline-flex">{data?.mapImageUrl ? 'Map available' : 'Spatial layer unavailable'}</span>
    </div>
    {data?.mapImageUrl && !imageError
      ? <img src={data.mapImageUrl} alt={data.description || 'Flood-risk map supplied by the backend'} onError={() => setFailedImageUrl(data.mapImageUrl)} className="mx-4 mb-4 max-h-[340px] w-[calc(100%-2rem)] rounded-xl border border-slate-200 object-cover sm:mx-5 sm:w-[calc(100%-2.5rem)]" />
      : <div className="mx-4 mb-4 flex min-h-[260px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-gradient-to-br from-slate-50 to-blue-50/60 px-5 text-center sm:mx-5 sm:mb-5 sm:min-h-[300px]">
        <span className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-blue-600 shadow-sm ring-1 ring-slate-200/70"><MapPin size={23} /></span>
        <p className="text-sm font-semibold text-slate-800">{imageError ? 'Flood-risk map could not be loaded' : 'Spatial flood-risk map data unavailable'}</p>
        <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-slate-500">{imageError ? 'The map image could not be displayed. Check the connection and try again later.' : 'AuraDB currently holds document-extracted Zone, Risk, and Infrastructure graph entities; GIS flood-risk map tiles are not ingested yet.'}</p>
      </div>}
    {data?.mapImageUrl && !imageError && <p className="px-5 pb-4 text-xs text-slate-500 sm:px-6">{data.description || 'Flood-risk map supplied by the backend.'}</p>}
  </section>;
}
