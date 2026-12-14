import { useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  FileText,
  Info,
  Landmark,
  Loader2,
  Maximize2,
  Pencil,
  RefreshCw,
  Upload,
  X,
  XCircle,
} from 'lucide-react';
import type { DocumentChunk, DocumentEntity, OracleDocument } from '../../types/documents';
import { DocumentStatusBadge } from './DocumentTable';

export type PreviewTab = 'document' | 'info' | 'extracted' | 'entities' | 'usage';

export function DocumentInspector({
  document,
  chunks = [],
  entities = [],
  isLoadingContext = false,
  onClose,
  onEdit,
  onOpenFullScreen,
  onRetry,
  onReplace,
  onViewDetails,
}: {
  document: OracleDocument | null;
  chunks?: DocumentChunk[];
  entities?: DocumentEntity[];
  isLoadingContext?: boolean;
  onClose: () => void;
  onEdit: (doc: OracleDocument) => void;
  onOpenFullScreen?: (doc: OracleDocument) => void;
  onRetry?: (doc: OracleDocument) => void;
  onReplace?: (doc: OracleDocument) => void;
  onViewDetails?: (doc: OracleDocument) => void;
}) {
  const [activeTab, setActiveTab] = useState<PreviewTab>('document');
  const [selectedChunkIdx, setSelectedChunkIdx] = useState(0);

  if (!document) {
    return (
      <aside className="flex h-full min-h-[400px] flex-col items-center justify-center rounded-2xl border border-blue-200 bg-[#fbfdff] p-8 text-center shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
        <FileText size={32} className="text-slate-300" />
        <h3 className="mt-3 text-sm font-bold text-slate-800">Select a document</h3>
        <p className="mt-1 max-w-xs text-xs text-slate-500">
          Choose a document from the table on the left to inspect its indexed chunks and provenance.
        </p>
      </aside>
    );
  }

  const isLive = Boolean(document.isLiveBackend);
  const safeChunkIdx = chunks.length > 0 ? Math.min(selectedChunkIdx, chunks.length - 1) : 0;
  const activeChunk = chunks[safeChunkIdx];
  const totalPagesLabel = document.pages !== null ? `${document.pages} pages` : 'Page count unavailable';
  const coverage = document.coveragePreview;

  return (
    <aside className="flex h-full flex-col">
      <div className="flex flex-1 flex-col overflow-hidden rounded-2xl border border-blue-200 bg-[#fbfdff] shadow-[0_12px_28px_-14px_rgba(15,23,42,0.25),0_4px_10px_-6px_rgba(15,23,42,0.14)]">
        {/* Header with Title and Metadata */}
        <div className="border-b border-slate-100 p-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex min-w-0 flex-1 items-start gap-3">
              <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-rose-500 text-white shadow-sm">
                <FileText size={18} />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="truncate text-sm font-bold text-slate-900">{document.title}</h2>
                  <DocumentStatusBadge status={document.status} />
                </div>
                <p className="font-mono text-[11px] text-slate-500">
                  {document.id} · {document.fileName ?? document.source}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              aria-label="Close preview"
            >
              <X size={17} />
            </button>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-slate-500">
            <span className="flex items-center gap-1 font-medium text-slate-700">
              <Landmark size={12} className="text-slate-400" />
              {document.source}
            </span>
            <span className="text-slate-300">|</span>
            <span>{document.type}</span>
            <span className="text-slate-300">|</span>
            <span>{document.chunksCount ?? chunks.length} indexed chunks</span>
            <span className="text-slate-300">|</span>
            <span>{totalPagesLabel}</span>
          </div>

          {/* Coverage / Partial Ingestion Notice */}
          {isLive && (
            <div className="mt-3.5 rounded-xl border border-amber-200 bg-amber-50/90 p-3.5 text-xs text-amber-950">
              <div className="flex items-center gap-2">
                <AlertTriangle size={16} className="shrink-0 text-amber-600" />
                <h3 className="text-xs font-bold">Controlled Knowledge Coverage</h3>
              </div>
              <p className="mt-1.5 text-[11px] leading-relaxed">
                {coverage?.total_pdf_chunks
                  ? `${coverage.ingested_chunks ?? document.chunksCount ?? 0} of ${coverage.total_pdf_chunks} PDF chunks across ${coverage.total_pages ?? document.pages ?? '?'} pages are persisted in AuraDB. Remaining chunks await human review before ingestion.`
                  : `${document.chunksCount ?? chunks.length} chunk(s) are currently persisted in AuraDB. Unapproved pages are omitted rather than fabricated.`}
              </p>
            </div>
          )}

          {/* Mock-only Failure Banner */}
          {!isLive && (document.status === 'failed' || document.status === 'partially_processed') && (
            <div className={`mt-3.5 rounded-xl border p-3.5 text-xs ${document.status === 'partially_processed' ? 'border-amber-200 bg-amber-50/90 text-amber-950' : 'border-rose-200 bg-rose-50/90 text-rose-950'}`}>
              <div className="flex items-center gap-2">
                {document.status === 'partially_processed' ? (
                  <AlertTriangle size={17} className="shrink-0 text-amber-600" />
                ) : (
                  <AlertCircle size={17} className="shrink-0 text-rose-600" />
                )}
                <h3 className="text-xs font-bold sm:text-sm">
                  {document.status === 'partially_processed' ? 'Document Partially Processed' : 'Document Processing Failed'}
                </h3>
              </div>
              <div className="mt-2 space-y-1 text-[11px]">
                <p><span className="font-bold">Reason:</span> {document.failureDetails?.reason ?? 'Processing incomplete.'}</p>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => onRetry?.(document)} className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800">
                  <RefreshCw size={13} /> <span>Retry Processing</span>
                </button>
                <button type="button" onClick={() => onReplace?.(document)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50">
                  <Upload size={13} /> <span>Replace Document</span>
                </button>
                <button type="button" onClick={() => onViewDetails?.(document)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50">
                  <Info size={13} /> <span>View Details</span>
                </button>
              </div>
              {document.stages && document.stages.length > 0 && (
                <div className="mt-3 border-t border-slate-200/60 pt-2.5 space-y-1 font-mono text-[10px]">
                  {document.stages.map((st) => (
                    <div key={st.name} className="flex items-center justify-between py-0.5">
                      <span className="flex items-center gap-1.5">
                        {st.status === 'completed' && <CheckCircle2 size={12} className="text-emerald-600" />}
                        {st.status === 'failed' && <XCircle size={12} className="text-rose-600" />}
                        {st.status === 'current' && <Loader2 size={12} className="animate-spin text-blue-600" />}
                        <span>{st.label}</span>
                      </span>
                      <span className="capitalize text-slate-500">{st.status}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Tabs */}
          <div className="mt-4 flex items-center gap-5 overflow-x-auto border-b border-slate-100 pb-0.5 text-xs font-semibold">
            {[
              { id: 'document' as const, label: 'Indexed Excerpts' },
              { id: 'info' as const, label: 'Document Information' },
              { id: 'extracted' as const, label: 'All Chunks' },
              { id: 'entities' as const, label: 'Related Entities' },
              { id: 'usage' as const, label: 'Usage in Analyses' },
            ].map(({ id, label }) => (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                className={`shrink-0 border-b-2 pb-2 transition-colors ${
                  activeTab === id
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-slate-500 hover:text-slate-800'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {/* Tab 1: Persisted Chunk Preview */}
        {activeTab === 'document' && (
          <div className="flex min-h-0 flex-1 flex-col">
            <div className="flex flex-1 min-h-[380px] flex-col justify-between bg-[#f4f7fb] p-5">
              {isLoadingContext ? (
                <div className="flex flex-1 items-center justify-center text-xs text-slate-600">
                  <Loader2 size={18} className="mr-2 animate-spin text-blue-600" />
                  Loading persisted chunks from AuraDB…
                </div>
              ) : activeChunk ? (
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3 text-[11px] text-slate-600">
                    <span className="font-mono font-bold text-blue-800">{activeChunk.id}</span>
                    <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-semibold text-blue-700">
                      Page {activeChunk.page}
                    </span>
                  </div>
                  <p className="whitespace-pre-line text-sm leading-relaxed text-slate-800">
                    {activeChunk.content}
                  </p>
                  {activeChunk.extractedEntities.length > 0 && (
                    <div className="mt-4 flex flex-wrap gap-1.5 border-t border-slate-100 pt-3">
                      {activeChunk.extractedEntities.map((ent) => (
                        <span key={ent} className="rounded-md bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-800">
                          {ent}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center">
                  <FileText size={26} className="mb-2 text-slate-400" />
                  <p className="text-sm font-semibold text-slate-800">No indexed chunks persisted yet</p>
                  <p className="mt-1 max-w-xs text-xs text-slate-500">
                    {document.summary || 'Persisted chunks appear here once extracted and validated.'}
                  </p>
                </div>
              )}
            </div>

            <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50/80 px-4 py-2.5">
              <div className="flex items-center gap-1.5 text-xs text-slate-600">
                <button
                  type="button"
                  disabled={safeChunkIdx <= 0}
                  onClick={() => setSelectedChunkIdx((i) => Math.max(0, i - 1))}
                  className="rounded p-1 text-slate-500 hover:bg-slate-200 disabled:opacity-40"
                  aria-label="Previous chunk"
                >
                  <ChevronLeft size={16} />
                </button>
                <span>Chunk</span>
                <span className="font-bold text-slate-800">
                  {chunks.length > 0 ? safeChunkIdx + 1 : 0}
                </span>
                <span>of {chunks.length}</span>
                <button
                  type="button"
                  disabled={safeChunkIdx >= chunks.length - 1}
                  onClick={() => setSelectedChunkIdx((i) => Math.min(chunks.length - 1, i + 1))}
                  className="rounded p-1 text-slate-500 hover:bg-slate-200 disabled:opacity-40"
                  aria-label="Next chunk"
                >
                  <ChevronRight size={16} />
                </button>
              </div>

              <button
                type="button"
                onClick={() => onOpenFullScreen?.(document)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0284c7] px-4 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#0369a1]"
              >
                <Maximize2 size={13} />
                <span>Open Reader</span>
              </button>
            </div>
          </div>
        )}

        {/* Tab 2: Document Information */}
        {activeTab === 'info' && (
          <div className="flex-1 min-h-[380px] overflow-y-auto p-5 text-xs">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                  <FileText size={15} />
                </span>
                <h3 className="text-sm font-bold text-slate-900">Document Information</h3>
              </div>

              {!isLive && (
                <button
                  type="button"
                  onClick={() => onEdit(document)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 hover:text-blue-600"
                >
                  <Pencil size={12} /> <span>Edit</span>
                </button>
              )}
            </div>

            <div className="mt-4 space-y-3">
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Document ID</span>
                <span className="font-mono font-semibold text-slate-950">{document.id}</span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Title</span>
                <span className="font-semibold text-slate-950">{document.title}</span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Source Path</span>
                <span className="font-mono text-slate-900">{document.source}</span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Document Type</span>
                <span className="font-semibold text-slate-900">{document.type}</span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Publication Date</span>
                <span className="font-medium text-slate-900">{document.publicationDate || 'Unknown / Not provided'}</span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Status</span>
                <div><DocumentStatusBadge status={document.status} /></div>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Indexed Chunks</span>
                <span className="font-medium text-slate-900">{document.chunksCount ?? chunks.length}</span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Domain Entities</span>
                <span className="font-medium text-slate-900">{document.entitiesCount ?? entities.length}</span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Claims / Evidence</span>
                <span className="font-medium text-slate-900">
                  {document.claimsCount ?? '—'} claims · {document.evidenceCount ?? '—'} evidence
                </span>
              </div>
              <div className="grid grid-cols-[135px_1fr] items-center gap-2">
                <span className="font-semibold text-slate-600">Source Pages</span>
                <span className="font-medium text-slate-900">{document.pages ?? 'Unavailable'}</span>
              </div>
            </div>
          </div>
        )}

        {/* Tab 3: All Persisted Chunks */}
        {activeTab === 'extracted' && (
          <div className="flex-1 min-h-[380px] overflow-y-auto p-4 text-xs space-y-3">
            {chunks.length > 0 ? (
              chunks.map((ch) => (
                <div key={ch.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                  <div className="mb-1.5 flex items-center justify-between text-[11px] font-bold text-slate-700">
                    <span className="font-mono text-blue-800">{ch.id}</span>
                    <span>Page {ch.page}</span>
                  </div>
                  <p className="whitespace-pre-line leading-relaxed text-slate-800">{ch.content}</p>
                </div>
              ))
            ) : (
              <p className="py-10 text-center text-slate-500">No persisted chunks available for this document.</p>
            )}
          </div>
        )}

        {/* Tab 4: Real Related Entities */}
        {activeTab === 'entities' && (
          <div className="flex-1 min-h-[380px] overflow-y-auto p-4">
            <p className="text-xs text-slate-600">
              Persisted entities extracted from this document ({entities.length} linked):
            </p>
            {entities.length > 0 ? (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {entities.map((ent) => (
                  <span key={ent.id} className="inline-flex items-center gap-1 rounded-lg bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-800">
                    <span>{ent.name}</span>
                    <span className="rounded bg-white/80 px-1 text-[10px] font-bold text-blue-600">{ent.type}</span>
                  </span>
                ))}
              </div>
            ) : (
              <p className="py-10 text-center text-xs text-slate-500">No extracted entities linked to this document.</p>
            )}
          </div>
        )}

        {/* Tab 5: Usage in Analyses */}
        {activeTab === 'usage' && (
          <div className="flex-1 min-h-[380px] overflow-y-auto p-4 text-xs text-slate-600">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-center">
              <p className="font-semibold text-slate-800">Analysis Usage Tracking Unavailable</p>
              <p className="mt-1 text-[11px] text-slate-500">
                Multi-agent decision analyses and persistent citation logs are disabled while LLM inference is frozen.
              </p>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
