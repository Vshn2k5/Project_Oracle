import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  CircleAlert,
  ExternalLink,
  FileText,
  LoaderCircle,
  Quote,
  Tag,
  X,
} from 'lucide-react';
import { evidenceApi } from '../../services/api/evidenceApi';
import type { BackendEvidenceDetailResponse } from '../../types/oracleApi';

function renderHighlightedPreview(preview?: string | null, span?: [number, number] | null) {
  if (!preview) return <span className="text-slate-400">Chunk excerpt preview unavailable.</span>;
  if (!span || span.length !== 2 || span[0] < 0 || span[1] <= span[0] || span[1] > preview.length) {
    return <span>{preview}</span>;
  }
  const before = preview.slice(0, span[0]);
  const highlighted = preview.slice(span[0], span[1]);
  const after = preview.slice(span[1]);
  return (
    <span>
      {before}
      <mark className="rounded bg-amber-200 px-1 py-0.5 font-semibold text-slate-950">{highlighted}</mark>
      {after}
    </span>
  );
}

export function EvidenceInspectionModal({
  evidenceId,
  onClose,
}: {
  evidenceId: string | null;
  onClose: () => void;
}) {
  const [data, setData] = useState<BackendEvidenceDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retryTick, setRetryTick] = useState(0);

  useEffect(() => {
    if (!evidenceId) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setData(null);

    evidenceApi
      .getEvidenceById(evidenceId, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setData(res);
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : 'Unable to load evidence record.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [evidenceId, retryTick]);

  if (!evidenceId) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Evidence provenance details"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="relative max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-100 text-amber-800">
              <Quote size={17} />
            </span>
            <div>
              <h3 className="text-base font-bold text-slate-900">Evidence Provenance Inspector</h3>
              <p className="font-mono text-xs text-slate-500">{evidenceId}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close evidence inspector"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700"
          >
            <X size={18} />
          </button>
        </div>

        {/* Body */}
        <div className="space-y-5 p-6 text-sm">
          {loading && (
            <div className="flex flex-col items-center justify-center py-12 text-slate-600">
              <LoaderCircle size={24} className="animate-spin text-blue-600" />
              <p className="mt-2 text-xs font-medium">Loading traceable provenance from AuraDB…</p>
            </div>
          )}

          {error && (
            <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900">
              <div className="flex items-center gap-2 font-bold">
                <CircleAlert size={16} /> Unable to inspect evidence record
              </div>
              <p className="mt-1">{error}</p>
              <button
                type="button"
                onClick={() => setRetryTick((t) => t + 1)}
                className="mt-3 rounded-lg bg-rose-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-800"
              >
                Retry
              </button>
            </div>
          )}

          {data && (
            <>
              {/* Quote */}
              <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
                <div className="mb-2 flex items-center justify-between text-xs">
                  <span className="font-bold uppercase tracking-wider text-amber-900">
                    Supporting Quotation
                  </span>
                  {data.supports !== null && data.supports !== undefined && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                      <CheckCircle2 size={12} />
                      {data.supports ? 'Supports Claim' : 'Refutes Claim'}
                    </span>
                  )}
                </div>
                <blockquote className="text-sm font-medium italic leading-relaxed text-slate-900">
                  &ldquo;{data.evidence_quote || 'Quote unavailable'}&rdquo;
                </blockquote>
                {data.evidence_span && (
                  <p className="mt-2 font-mono text-[11px] text-amber-800">
                    Character span in chunk: [{data.evidence_span[0]}, {data.evidence_span[1]}]
                  </p>
                )}
              </div>

              {/* Linked Claim & Subject Entity */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Linked Claim</p>
                  <p className="mt-1 text-xs font-semibold leading-relaxed text-slate-900">
                    {data.claim_statement || 'Unavailable'}
                  </p>
                  <p className="mt-2 font-mono text-[11px] text-slate-500">
                    {data.claim_id || '—'}
                    {data.claim_confidence !== null && data.claim_confidence !== undefined
                      ? ` · extractor score ${data.claim_confidence}`
                      : ''}
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Subject Entity</p>
                  <p className="mt-1 flex items-center gap-1.5 text-xs font-bold text-slate-900">
                    <Tag size={13} className="text-blue-600" />
                    {data.subject_entity_name || 'Unavailable'}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {data.subject_entity_labels.map((lbl) => (
                      <span key={lbl} className="rounded bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-800">
                        {lbl}
                      </span>
                    ))}
                    {data.subject_entity_id && (
                      <Link
                        to={`/graph?entityId=${encodeURIComponent(data.subject_entity_id)}`}
                        onClick={onClose}
                        className="inline-flex items-center gap-1 rounded bg-white px-2 py-0.5 text-[10px] font-semibold text-blue-700 ring-1 ring-blue-200 hover:bg-blue-50"
                      >
                        Inspect in Graph <ExternalLink size={10} />
                      </Link>
                    )}
                  </div>
                </div>
              </div>

              {/* Source Chunk Context */}
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2 text-xs">
                  <span className="flex items-center gap-1.5 font-bold text-slate-800">
                    <FileText size={14} className="text-blue-600" />
                    {data.source_title || data.document_id || 'Source Document'}
                    {data.page_number !== null && data.page_number !== undefined ? ` · Page ${data.page_number}` : ''}
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">{data.chunk_id || '—'}</span>
                </div>
                <p className="whitespace-pre-line text-xs leading-relaxed text-slate-700">
                  {renderHighlightedPreview(data.chunk_preview, data.evidence_span)}
                </p>
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-[11px] text-slate-500">
                  <span>Origin: {data.source_origin || 'Unknown'} · Path: {data.source_path || 'Unknown'}</span>
                  {data.document_id && (
                    <Link
                      to={`/documents/${encodeURIComponent(data.document_id)}${data.page_number ? `?page=${data.page_number}` : ''}`}
                      onClick={onClose}
                      className="inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline"
                    >
                      Open in Document Reader <ExternalLink size={11} />
                    </Link>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
