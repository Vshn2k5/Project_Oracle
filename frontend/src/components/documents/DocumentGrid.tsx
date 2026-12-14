import { BookOpen, Eye, FileText, GitBranch, Layers, MoreVertical, Pencil, Trash2 } from 'lucide-react';
import { useState } from 'react';
import type { OracleDocument } from '../../types/documents';
import { DocumentStatusBadge } from './DocumentTable';

const stageLabels = ['OCR', 'Chunking', 'NER', 'Graph', 'Vector'];

export function DocumentGrid({
  documents,
  selectedId,
  onSelect,
  onOpenReader,
  onEdit,
  onDelete,
}: {
  documents: OracleDocument[];
  selectedId?: string;
  onSelect: (doc: OracleDocument) => void;
  onOpenReader: (doc: OracleDocument) => void;
  onAskOracle?: (doc: OracleDocument) => void;
  onOpenGraph?: (doc: OracleDocument) => void;
  onEdit: (doc: OracleDocument) => void;
  onDelete: (doc: OracleDocument) => void;
}) {
  const [activeMenuId, setActiveMenuId] = useState<string | null>(null);

  if (!documents.length) {
    return (
      <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-blue-200 bg-[#fbfdff] px-6 py-16 text-center dark:border-[#203c5d] dark:bg-[#0f2742]">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-950/60 dark:text-blue-400">
          <FileText size={24} />
        </div>
        <h2 className="mt-3 text-base font-bold text-slate-900 dark:text-white">No documents found</h2>
        <p className="mt-1 max-w-sm text-xs leading-relaxed text-slate-500 dark:text-slate-400">
          Try adjusting your search criteria or upload a new flood planning document.
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {documents.map((doc) => {
        const isSelected = selectedId === doc.id;
        const chunks = doc.chunksCount ?? 0;
        const entities = doc.entitiesCount ?? 0;

        // Stages progress
        const isFailed = doc.status === 'failed';
        const isCompleted = doc.status === 'indexed' || doc.status === 'verified';
        const isProcessing = doc.status === 'processing';

        return (
          <article
            key={doc.id}
            onClick={() => onSelect(doc)}
            className={`group relative flex flex-col justify-between rounded-2xl border border-slate-200 bg-[#fcfdff] p-5 shadow-[0_10px_24px_-14px_rgba(15,23,42,0.26),0_3px_8px_-5px_rgba(15,23,42,0.14)] transition-all hover:-translate-y-0.5 hover:shadow-[0_14px_28px_-12px_rgba(15,23,42,0.28),0_5px_10px_-5px_rgba(15,23,42,0.16)] dark:bg-[#0f2742] ${
              isSelected
                ? 'border-blue-500 ring-2 ring-blue-500/20 dark:border-sky-500'
                : 'border-blue-200 hover:border-blue-300 dark:border-[#203c5d] dark:hover:border-[#2c5380]'
            }`}
          >
            {/* Top Bar: Icon, Category & Actions Menu */}
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-blue-100 bg-blue-50 text-blue-600 dark:border-blue-900/50 dark:bg-blue-950/70 dark:text-blue-400">
                    <FileText size={20} />
                  </div>
                  <div>
                    <span className="font-mono text-[10px] font-bold tracking-wide text-slate-600 dark:text-slate-400">
                      {doc.id}
                    </span>
                    <p className="text-[11px] font-semibold text-slate-700 dark:text-slate-300">
                      {doc.department || doc.source}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                  <DocumentStatusBadge status={doc.status} />
                  <div className="relative">
                    <button
                      type="button"
                      onClick={() => setActiveMenuId(activeMenuId === doc.id ? null : doc.id)}
                      className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
                      aria-label="Document options"
                    >
                      <MoreVertical size={15} />
                    </button>
                    {activeMenuId === doc.id && (
                      <div
                        className="absolute right-0 top-7 z-30 w-36 rounded-xl border border-slate-200 bg-white p-1 shadow-lg dark:border-slate-700 dark:bg-slate-800"
                        onMouseLeave={() => setActiveMenuId(null)}
                      >
                        <button
                          type="button"
                          onClick={() => {
                            setActiveMenuId(null);
                            onEdit(doc);
                          }}
                          className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs text-slate-700 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-700/60"
                        >
                          <Pencil size={13} />
                          <span>Edit Info</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveMenuId(null);
                            onDelete(doc);
                          }}
                          className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/40"
                        >
                          <Trash2 size={13} />
                          <span>Delete</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Title & Summary */}
              <h3 className="mt-3.5 line-clamp-2 text-[15px] font-bold leading-5 tracking-tight text-slate-950 transition group-hover:text-blue-700 dark:text-white dark:group-hover:text-sky-300">
                {doc.title}
              </h3>
              <p className="mt-1.5 line-clamp-2 text-[13px] leading-5 text-slate-700 dark:text-slate-300">
                {doc.summary || 'Document ingested into Project Oracle knowledge base for evidence-based multi-agent flood mitigation.'}
              </p>

              {/* Pipeline Stages Mini Stepper */}
              <div className="mt-3.5 rounded-xl border border-slate-100 bg-slate-50/70 p-2.5 dark:border-[#1d3958] dark:bg-[#0c223a]">
                <div className="mb-1.5 flex items-center justify-between text-[10px]">
                  <span className="font-bold text-slate-800 dark:text-slate-200">Ingestion Pipeline</span>
                  <span className="font-mono text-slate-500 dark:text-slate-400">
                    {isCompleted ? '5/5 stages' : isProcessing ? '3/5 stages' : isFailed ? 'Error' : 'Queued'}
                  </span>
                </div>
                <div className="grid grid-cols-5 gap-1">
                  {stageLabels.map((stage, idx) => {
                    const isStageDone = isCompleted || (isProcessing && idx < 3);
                    const isCurrent = isProcessing && idx === 2;
                    return (
                      <div
                        key={stage}
                        className={`flex flex-col items-center justify-center rounded-md py-1 text-[8px] font-bold ${
                          isStageDone
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
                            : isCurrent
                            ? 'animate-pulse bg-blue-100 text-blue-800 dark:bg-blue-900/60 dark:text-blue-300'
                            : isFailed && idx >= 1
                            ? 'bg-rose-100 text-rose-800 dark:bg-rose-950/50 dark:text-rose-300'
                            : 'bg-slate-200/70 text-slate-500 dark:bg-slate-800 dark:text-slate-400'
                        }`}
                        title={`${stage} stage`}
                      >
                        {stage}
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Tags */}
              {doc.tags && doc.tags.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1">
                  {doc.tags.slice(0, 3).map((tag) => (
                    <span
                      key={tag}
                      className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:bg-[#1a3858] dark:text-slate-300"
                    >
                      #{tag}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Bottom Meta & Action Buttons */}
            <div className="mt-4 border-t border-slate-100 pt-3 dark:border-[#1e3b5c]">
              <div className="flex items-center justify-between text-xs font-medium text-slate-700 dark:text-slate-300">
                <span className="flex items-center gap-1 font-medium">
                  <Layers size={13} className="text-indigo-500" />
                  {chunks} chunks
                </span>
                <span className="flex items-center gap-1 font-medium">
                  <GitBranch size={13} className="text-cyan-500" />
                  {entities} entities
                </span>
                <span>{doc.pages} pages</span>
              </div>

              <div className="mt-3 flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                <button
                  type="button"
                  onClick={() => onSelect(doc)}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:border-blue-300 hover:bg-blue-50/50 hover:text-blue-700 dark:border-[#294668] dark:bg-[#112d4d] dark:text-slate-200 dark:hover:bg-[#183d66]"
                >
                  <Eye size={13} />
                  <span>Inspect</span>
                </button>
                <button
                  type="button"
                  onClick={() => onOpenReader(doc)}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-blue-600 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-blue-700 dark:bg-blue-700 dark:hover:bg-blue-600"
                >
                  <BookOpen size={13} />
                  <span>Read</span>
                </button>
              </div>
            </div>
          </article>
        );
      })}
    </div>
  );
}
