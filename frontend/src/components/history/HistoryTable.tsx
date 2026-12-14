import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  MoreVertical,
  ExternalLink,
  GitBranch,
  RotateCcw,
  Archive,
  FileText,
  Clock,
  BookOpen,
} from 'lucide-react';
import type { AnalysisItemSummary } from '../../types/history';
import { HistoryStatusBadge } from './HistoryStatusBadge';

/* ──────────────────────────────────────────────────────────────────────────────
 *  HistoryTable — desktop data table & mobile cards for Analysis History.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  items: AnalysisItemSummary[];
  isLoading: boolean;
  onRerun: (analysisId: string) => void;
  onArchive: (analysisId: string) => void;
}

export function HistoryTable({ items, isLoading, onRerun, onArchive }: Props) {
  const navigate = useNavigate();
  const [activeMenuId, setActiveMenuId] = useState<string | null>(null);

  if (isLoading) {
    return (
      <div className="flex h-64 flex-col items-center justify-center rounded-2xl border border-blue-200 bg-[#fcfdff] p-8 shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
        <div className="h-8 w-8 animate-spin rounded-full border-3 border-slate-200 border-t-blue-600" />
        <p className="mt-3 text-xs font-medium text-slate-500">Loading analysis history records…</p>
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="flex h-64 flex-col items-center justify-center rounded-2xl border border-blue-200 bg-[#fcfdff] p-8 text-center shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
          <BookOpen size={24} />
        </div>
        <h3 className="text-sm font-bold text-slate-900">No Analysis Records Found</h3>
        <p className="mt-1 max-w-sm text-xs text-slate-500">
          No previous decision analyses match your selected filters. Try clearing your filters or create a new analysis.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-blue-200 bg-[#fcfdff] shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
      {/* Desktop Table View */}
      <div className="hidden lg:block overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-blue-100 bg-[#f2f6fb] text-[11px] font-extrabold uppercase tracking-[0.1em] text-slate-800">
              <th scope="col" className="py-3.5 px-4">Decision question</th>
              <th scope="col" className="py-3.5 px-4">Category</th>
              <th scope="col" className="py-3.5 px-4">Date &amp; Time</th>
              <th scope="col" className="py-3.5 px-4">Status</th>
              <th scope="col" className="py-3.5 px-4">Evidence</th>
              <th scope="col" className="py-3.5 px-4 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 font-medium text-slate-800">
            {items.map((item) => (
              <tr
                key={item.id}
                className="transition-colors hover:bg-slate-50/70"
              >
                {/* Question */}
                <td className="py-3.5 px-4 max-w-md">
                  <div className="flex items-start gap-2.5">
                    <span className="mt-0.5 rounded-md border border-blue-100 bg-blue-50 px-1.5 py-0.5 font-mono text-[10px] font-bold text-blue-800">
                      {item.displayId}
                    </span>
                    <div>
                      <button
                        onClick={() => navigate(`/history/${item.id}`)}
                        className="text-left text-[13px] font-bold leading-5 text-blue-900 transition-colors hover:text-blue-700 line-clamp-2"
                      >
                        {item.question}
                      </button>
                    </div>
                  </div>
                </td>

                {/* Category */}
                <td className="py-3.5 px-4 whitespace-nowrap">
                  <span className="inline-block rounded-md border border-slate-200 bg-slate-100 px-2 py-1 text-[11px] font-bold text-slate-800">
                    {item.category}
                  </span>
                </td>

                {/* Date */}
                <td className="py-3.5 px-4 whitespace-nowrap text-slate-800">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold">
                    <Clock size={12} className="text-slate-500" />
                    <span>{item.timestamp}</span>
                  </div>
                </td>

                {/* Status */}
                <td className="py-3.5 px-4 whitespace-nowrap">
                  <HistoryStatusBadge status={item.status} size="sm" />
                </td>

                {/* Evidence */}
                <td className="py-3.5 px-4 whitespace-nowrap">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-800">
                    <FileText size={13} className="text-blue-700" />
                    {item.evidenceCount} sources
                  </span>
                </td>

                {/* Action */}
                <td className="py-3.5 px-4 text-right whitespace-nowrap relative">
                  <div className="inline-flex items-center gap-2">
                    <button
                      onClick={() => navigate(`/history/${item.id}`)}
                      className="rounded-xl border border-blue-700 bg-blue-700 px-3 py-1.5 text-xs font-bold text-white shadow-[0_4px_12px_rgba(29,78,216,0.22)] transition hover:border-blue-800 hover:bg-blue-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
                    >
                      View Analysis
                    </button>

                    {/* Action Dropdown Toggle */}
                    <div className="relative inline-block text-left">
                      <button
                        onClick={() => setActiveMenuId(activeMenuId === item.id ? null : item.id)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                        aria-label="More options"
                      >
                        <MoreVertical size={16} />
                      </button>

                      {activeMenuId === item.id && (
                        <>
                          <div
                            className="fixed inset-0 z-10"
                            onClick={() => setActiveMenuId(null)}
                          />
                          <div className="absolute right-0 z-20 mt-1 w-48 rounded-xl border border-slate-200 bg-white py-1 shadow-lg">
                            <button
                              onClick={() => {
                                navigate(`/history/${item.id}`);
                                setActiveMenuId(null);
                              }}
                              className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                            >
                              <ExternalLink size={14} className="text-slate-400" /> View Analysis
                            </button>
                            <button
                              onClick={() => {
                                onRerun(item.id);
                                setActiveMenuId(null);
                              }}
                              className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                            >
                              <RotateCcw size={14} className="text-slate-400" /> Re-run Analysis
                            </button>
                            <button
                              onClick={() => {
                                navigate(`/graph?entityId=${item.id}`);
                                setActiveMenuId(null);
                              }}
                              className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                            >
                              <GitBranch size={14} className="text-slate-400" /> Open Knowledge Graph
                            </button>
                            <button
                              onClick={() => {
                                onArchive(item.id);
                                setActiveMenuId(null);
                              }}
                              className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50"
                            >
                              <Archive size={14} /> Archive Record
                            </button>
                          </div>
                        </>
                      )}
                    </div>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile/Tablet Card View */}
      <div className="divide-y divide-slate-100 lg:hidden">
        {items.map((item) => (
          <div key={item.id} className="p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <span className="rounded-md border border-blue-100 bg-blue-50 px-1.5 py-0.5 font-mono text-[10px] font-bold text-blue-800">
                {item.displayId}
              </span>
              <HistoryStatusBadge status={item.status} size="sm" />
            </div>

            <button
              onClick={() => navigate(`/history/${item.id}`)}
              className="text-left text-sm font-bold leading-5 text-blue-900 hover:text-blue-700"
            >
              {item.question}
            </button>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-blue-100 pt-2 text-xs text-slate-700">
              <span className="font-bold text-slate-800">{item.category}</span>
              <span className="font-medium">{item.timestamp}</span>
              <span className="font-semibold text-slate-800">{item.evidenceCount} sources</span>
            </div>

            <div className="flex items-center justify-end gap-2 pt-1">
              <button
                onClick={() => onRerun(item.id)}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Re-run
              </button>
              <button
                onClick={() => navigate(`/history/${item.id}`)}
                className="rounded-xl border border-blue-700 bg-blue-700 px-4 py-1.5 text-xs font-bold text-white shadow-[0_4px_12px_rgba(29,78,216,0.22)] transition hover:bg-blue-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
              >
                View Analysis
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
