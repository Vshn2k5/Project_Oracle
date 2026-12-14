import { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileText,
  Info,
  Loader2,
  MoreVertical,
  Pencil,
  RefreshCw,
  Trash2,
  Upload,
  XCircle,
} from 'lucide-react';
import type { OracleDocument } from '../../types/documents';

export function DocumentStatusBadge({ status }: { status: OracleDocument['status'] }) {
  if (status === 'indexed' || status === 'verified') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
        <CheckCircle2 size={12} className="text-emerald-600" />
        Processed
      </span>
    );
  }
  if (status === 'partially_processed') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700 border border-amber-200">
        <AlertTriangle size={12} className="text-amber-600" />
        Partially Processed
      </span>
    );
  }
  if (status === 'processing') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700">
        <Loader2 size={12} className="animate-spin text-blue-600" />
        Processing
      </span>
    );
  }
  if (status === 'failed') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-rose-50 px-2.5 py-0.5 text-[11px] font-semibold text-rose-700 border border-rose-200">
        <XCircle size={12} className="text-rose-600" />
        Failed
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
      Uploaded
    </span>
  );
}

export function DocumentTable({
  documents,
  selectedId,
  onSelect,
  onEdit,
  onDelete,
  onRetry,
  onReplace,
  onViewDetails,
}: {
  documents: OracleDocument[];
  selectedId?: string;
  selectedIds?: string[];
  onToggleSelectId?: (id: string) => void;
  onToggleSelectAll?: () => void;
  onSelect: (document: OracleDocument) => void;
  onEdit?: (document: OracleDocument) => void;
  onDelete?: (document: OracleDocument) => void;
  onRetry?: (document: OracleDocument) => void;
  onReplace?: (document: OracleDocument) => void;
  onViewDetails?: (document: OracleDocument) => void;
}) {
  const [activeMenuId, setActiveMenuId] = useState<string | null>(null);

  return (
    <div className="flex h-full flex-col justify-between overflow-hidden rounded-2xl border border-blue-200 bg-[#fbfdff] shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
      <div className="flex-1 overflow-x-auto">
        <table className="w-full min-w-[700px] border-collapse text-left">
          <thead className="border-b border-blue-100 bg-[#f2f6fb] text-[11px] font-extrabold uppercase tracking-[0.08em] text-slate-800">
            <tr>
              <th scope="col" className="px-4 py-3.5">
                <span className="flex items-center gap-1 cursor-pointer select-none hover:text-slate-900">
                  Title <span className="text-[10px] text-slate-400">↕</span>
                </span>
              </th>
              <th scope="col" className="px-3 py-3.5">Type</th>
              <th scope="col" className="px-3 py-3.5">Source</th>
              <th scope="col" className="px-3 py-3.5">Upload Date</th>
              <th scope="col" className="px-3 py-3.5">Status</th>
              <th scope="col" className="px-3 py-3.5">Entities</th>
              <th scope="col" className="px-3 py-3.5 text-center">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-xs">
            {documents.map((doc) => {
              const isSelected = selectedId === doc.id;
              const isExcel = doc.fileName?.endsWith('.xlsx') || doc.fileName?.endsWith('.csv');

              return (
                <tr
                  key={doc.id}
                  onClick={() => onSelect(doc)}
                  className={`group cursor-pointer transition-colors ${
                    isSelected
                      ? 'bg-blue-50/70 font-medium'
                      : 'hover:bg-slate-50/80'
                  }`}
                >
                  {/* Title & Filename */}
                  <td className="max-w-[240px] px-4 py-3.5">
                    <div className="flex items-start gap-2.5">
                      <span className="mt-0.5 shrink-0">
                        {isExcel ? (
                          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500 text-[10px] font-bold text-white shadow-sm">
                            XLS
                          </span>
                        ) : (
                          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-rose-500 text-[10px] font-bold text-white shadow-sm">
                            <FileText size={14} />
                          </span>
                        )}
                      </span>
                      <div className="min-w-0">
                        <span className="block truncate font-bold text-slate-900 group-hover:text-blue-700">
                          {doc.title}
                        </span>
                        <span className="mt-0.5 block truncate text-[11px] font-medium text-slate-600">
                          {doc.fileName ?? `${doc.id}.pdf`}
                        </span>
                      </div>
                    </div>
                  </td>

                  {/* Type */}
                  <td className="px-3 py-3.5">
                    <span className="inline-block whitespace-nowrap rounded-lg border border-blue-100 bg-blue-50 px-2.5 py-1 text-[11px] font-bold text-blue-800">
                      {doc.type}
                    </span>
                  </td>

                  {/* Source */}
                  <td className="px-3 py-3.5 font-medium text-slate-800">
                    {doc.source}
                  </td>

                  {/* Upload Date */}
                  <td className="whitespace-nowrap px-3 py-3.5 font-medium text-slate-800">
                    {doc.uploadedAt || doc.publicationDate || '—'}
                  </td>

                  {/* Status */}
                  <td className="px-3 py-3.5">
                    <DocumentStatusBadge status={doc.status} />
                  </td>

                  {/* Chunks / Entities Count */}
                  <td className="px-3 py-3.5 font-medium text-slate-700">
                    {doc.entitiesCount && doc.entitiesCount > 0
                      ? `${doc.entitiesCount} entities`
                      : doc.chunksCount !== undefined
                        ? `${doc.chunksCount} chunks`
                        : '—'}
                  </td>

                  {/* Actions (Three Dots Popover Menu) */}
                  <td className="relative px-3 py-3.5 text-center text-slate-400" onClick={(e) => e.stopPropagation()}>
                    <button
                      type="button"
                      onClick={() => setActiveMenuId(activeMenuId === doc.id ? null : doc.id)}
                      className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors"
                      title="Document actions"
                      aria-label={`Actions for ${doc.title}`}
                    >
                      <MoreVertical size={16} />
                    </button>

                    {/* Popover Menu containing Select, Edit, Delete, Retry, Replace */}
                    {activeMenuId === doc.id && (
                      <>
                        <div
                          className="fixed inset-0 z-30"
                          onClick={() => setActiveMenuId(null)}
                        />
                        <div className="absolute right-3 top-10 z-40 w-52 rounded-xl border border-slate-200 bg-white p-1 text-left text-xs shadow-xl ring-1 ring-black/5">
                          <button
                            type="button"
                            onClick={() => {
                              setActiveMenuId(null);
                              onSelect(doc);
                            }}
                            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                          >
                            <Eye size={14} className="text-slate-400" /> Inspect Document
                          </button>
                          {!doc.isLiveBackend ? (
                            <>
                              <button
                                type="button"
                                onClick={() => {
                                  setActiveMenuId(null);
                                  onEdit?.(doc);
                                }}
                                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 font-medium text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                              >
                                <Pencil size={14} className="text-slate-400" /> Edit Metadata
                              </button>

                              {(doc.status === 'failed' || doc.status === 'partially_processed') && (
                                <>
                                  <div className="my-1 border-t border-slate-100" />
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setActiveMenuId(null);
                                      onViewDetails?.(doc);
                                    }}
                                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 font-medium text-amber-700 hover:bg-amber-50"
                                  >
                                    <Info size={14} /> View Details
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setActiveMenuId(null);
                                      onRetry?.(doc);
                                    }}
                                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 font-medium text-blue-700 hover:bg-blue-50"
                                  >
                                    <RefreshCw size={14} /> Retry Processing
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setActiveMenuId(null);
                                      onReplace?.(doc);
                                    }}
                                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 font-medium text-slate-700 hover:bg-slate-50"
                                  >
                                    <Upload size={14} /> Replace Document
                                  </button>
                                </>
                              )}

                              <div className="my-1 border-t border-slate-100" />
                              <button
                                type="button"
                                onClick={() => {
                                  setActiveMenuId(null);
                                  onDelete?.(doc);
                                }}
                                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 font-medium text-rose-600 hover:bg-rose-50"
                              >
                                <Trash2 size={14} /> Delete Document
                              </button>
                            </>
                          ) : (
                            <p className="mt-1 border-t border-slate-100 px-3 py-2 text-[10px] text-slate-500">
                              Edit, retry, replace, and delete are disabled in read-only mode.
                            </p>
                          )}
                        </div>
                      </>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
        <span>Showing {documents.length} of {documents.length} persisted document{documents.length === 1 ? '' : 's'}</span>
        <div className="flex items-center gap-1">
          <button
            type="button"
            disabled
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-400 disabled:opacity-40"
            aria-label="Previous page"
          >
            <ChevronLeft size={14} />
          </button>
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-600 font-bold text-white shadow-sm">
            1
          </span>
          <button
            type="button"
            disabled
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-400 disabled:opacity-40"
            aria-label="Next page"
          >
            <ChevronRight size={14} />
          </button>
        </div>
      </div>
    </div>
  );
}
