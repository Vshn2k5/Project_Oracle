import { AlertCircle, Clock3, FileCheck, FileText, Plus } from 'lucide-react';
import type { OracleDocument } from '../../types/documents';

export function DocumentStatsHeader({
  documents,
  onUploadClick,
  uploadDisabled = false,
  uploadDisabledReason,
}: {
  documents: OracleDocument[];
  onUploadClick: () => void;
  uploadDisabled?: boolean;
  uploadDisabledReason?: string;
}) {
  const processedCount = documents.filter(
    (d) => d.status === 'indexed' || d.status === 'verified' || d.status === 'partially_processed',
  ).length;
  const processingCount = documents.filter((d) => d.status === 'processing').length;
  const failedCount = documents.filter((d) => d.status === 'failed').length;
  const totalCount = documents.length;

  const cards = [
    {
      label: 'Total Documents',
      value: totalCount,
      icon: FileText,
      iconColor: 'text-blue-600',
      iconBg: 'bg-blue-50 border-blue-100',
    },
    {
      label: 'Indexed / Partial',
      value: processedCount,
      icon: FileCheck,
      iconColor: 'text-emerald-600',
      iconBg: 'bg-emerald-50 border-emerald-100',
    },
    {
      label: 'Processing',
      value: processingCount,
      icon: Clock3,
      iconColor: 'text-blue-500',
      iconBg: 'bg-blue-50 border-blue-100',
    },
    {
      label: 'Failed',
      value: failedCount,
      icon: AlertCircle,
      iconColor: 'text-rose-500',
      iconBg: 'bg-rose-50 border-rose-100',
    },
  ];

  return (
    <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
      <div className="grid flex-1 grid-cols-2 gap-3 sm:grid-cols-4">
        {cards.map(({ label, value, icon: Icon, iconColor, iconBg }) => (
          <div
            key={label}
            className="flex items-center gap-3.5 rounded-2xl border border-blue-200 bg-gradient-to-br from-white to-[#f3f7fc] p-3.5 shadow-[0_10px_24px_-14px_rgba(15,23,42,0.26),0_3px_8px_-5px_rgba(15,23,42,0.14)] transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-[0_14px_28px_-12px_rgba(15,23,42,0.28),0_5px_10px_-5px_rgba(15,23,42,0.16)]"
          >
            <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${iconBg} ${iconColor}`}>
              <Icon size={20} />
            </div>
            <div>
              <p className="text-2xl font-bold leading-none tracking-tight text-slate-950">{value}</p>
              <p className="mt-1 text-xs font-semibold text-slate-700">{label}</p>
            </div>
          </div>
        ))}
      </div>

      <button
        type="button"
        onClick={onUploadClick}
        disabled={uploadDisabled}
        title={uploadDisabled ? uploadDisabledReason || 'Upload disabled in read-only mode' : 'Upload document'}
        className="inline-flex h-12 items-center justify-center gap-2 whitespace-nowrap rounded-xl bg-[#0284c7] px-5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#0369a1] disabled:cursor-not-allowed disabled:bg-slate-400"
      >
        <Plus size={18} />
        <span>{uploadDisabled ? 'Upload Disabled (Read-Only)' : 'Upload Documents'}</span>
      </button>
    </div>
  );
}
