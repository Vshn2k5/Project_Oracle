import { AlertCircle, AlertTriangle, CheckCircle2, Loader2, RefreshCw, Upload, X, XCircle } from 'lucide-react';
import type { OracleDocument, PipelineStageInfo } from '../../types/documents';
import { DocumentStatusBadge } from './DocumentTable';

const defaultStages: PipelineStageInfo[] = [
  { name: 'upload', label: 'PDF Upload', status: 'completed' },
  { name: 'text_extraction', label: 'Text Extraction', status: 'completed' },
  { name: 'ocr', label: 'OCR Processing', status: 'completed' },
  { name: 'normalization', label: 'Text Normalization', status: 'completed' },
  { name: 'chunking', label: 'Text Chunking', status: 'completed' },
  { name: 'entity_extraction', label: 'Entity & Relationship Extraction', status: 'failed', error: 'Service timeout or model failure' },
  { name: 'knowledge_graph', label: 'Knowledge Graph Construction', status: 'pending' },
  { name: 'embeddings', label: 'Vector Embeddings Generation', status: 'pending' },
  { name: 'indexing', label: 'Vector & Hybrid Indexing', status: 'pending' },
];

export function DocumentProcessingModal({
  document,
  isOpen,
  isRetrying,
  onClose,
  onRetry,
  onReplace,
}: {
  document: OracleDocument | null;
  isOpen: boolean;
  isRetrying?: boolean;
  onClose: () => void;
  onRetry: (doc: OracleDocument) => void;
  onReplace: (doc: OracleDocument) => void;
}) {
  if (!isOpen || !document) return null;

  const failure = document.failureDetails ?? {
    failedStage: 'text_extraction',
    failedStageName: 'Text Extraction',
    errorCode: 'PROCESSING_ERROR',
    reason: 'Unable to complete pipeline processing for this document.',
    message: 'An error occurred during pipeline execution.',
    retryable: true,
    userActions: ['Retry processing', 'Replace the document with a clean copy', 'Inspect failure details'],
  };

  const stages: PipelineStageInfo[] = document.stages && document.stages.length > 0 ? document.stages : defaultStages;
  const isPartial = document.status === 'partially_processed';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-xs">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl border border-slate-200 bg-white shadow-2xl overflow-hidden">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-3">
            <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${isPartial ? 'bg-amber-100 text-amber-700' : 'bg-rose-100 text-rose-700'}`}>
              {isPartial ? <AlertTriangle size={20} /> : <AlertCircle size={20} />}
            </span>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                {isPartial ? 'Document Partially Processed' : 'Document Processing Failed'}
              </h2>
              <p className="font-mono text-xs text-slate-500">{document.fileName ?? `${document.id}.pdf`}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X size={18} />
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 text-xs">
          {/* Main Error Callout Card */}
          <div className={`rounded-xl border p-4.5 ${isPartial ? 'border-amber-200 bg-amber-50/70 text-amber-950' : 'border-rose-200 bg-rose-50/70 text-rose-950'}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="font-mono text-[11px] font-bold uppercase tracking-wider opacity-70">
                  {failure.errorCode}
                </span>
                <h3 className="mt-0.5 text-sm font-bold">
                  Failed during: <span className="underline decoration-2">{failure.failedStageName}</span>
                </h3>
              </div>
              <DocumentStatusBadge status={document.status} />
            </div>

            <div className="mt-3 space-y-2 leading-relaxed">
              <div>
                <span className="font-bold">Reason:</span> {failure.reason}
              </div>
              <p className="text-[11px] opacity-90">{failure.message}</p>

              {failure.suggestedFix && (
                <div className="mt-3 rounded-lg border border-slate-200/60 bg-white p-3 text-slate-800 shadow-2xs">
                  <span className="font-bold text-slate-900">Suggested Action:</span> {failure.suggestedFix}
                </div>
              )}
            </div>

            {/* Recommended User Actions List */}
            <div className="mt-4 border-t border-slate-200/60 pt-3">
              <span className="font-bold block mb-1.5">What you can do:</span>
              <ul className="space-y-1 text-slate-800">
                {(failure.userActions || ['Retry processing', 'Replace document', 'View processing details']).map((action, idx) => (
                  <li key={idx} className="flex items-center gap-2">
                    <span className="h-1.5 w-1.5 rounded-full bg-slate-600" />
                    <span>{action}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Pipeline Execution Breakdown */}
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-3">
              Pipeline Execution Breakdown
            </h3>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5">
              {stages.map((stage) => {
                const isCompleted = stage.status === 'completed';
                const isFailed = stage.status === 'failed';
                const isCurrent = stage.status === 'current';
                const isSkipped = stage.status === 'skipped';

                return (
                  <div
                    key={stage.name}
                    className={`flex items-center justify-between rounded-lg border px-3.5 py-2.5 bg-white transition ${
                      isFailed ? 'border-rose-300 ring-1 ring-rose-100' : isCompleted ? 'border-emerald-100' : 'border-slate-200'
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <span className="shrink-0">
                        {isCompleted && <CheckCircle2 size={16} className="text-emerald-600" />}
                        {isFailed && <XCircle size={16} className="text-rose-600" />}
                        {isCurrent && <Loader2 size={16} className="animate-spin text-blue-600" />}
                        {isSkipped && <span className="text-xs text-slate-400">⊘</span>}
                        {stage.status === 'pending' && <span className="h-4 w-4 rounded-full border border-slate-300 inline-block" />}
                      </span>
                      <div>
                        <span className={`font-semibold ${isFailed ? 'text-rose-900' : isCompleted ? 'text-slate-900' : 'text-slate-600'}`}>
                          {stage.label}
                        </span>
                        {stage.error && (
                          <p className="text-[11px] font-mono text-rose-600 mt-0.5">{stage.error}</p>
                        )}
                      </div>
                    </div>
                    {stage.timestamp && (
                      <span className="text-[10px] text-slate-400 font-mono">{stage.timestamp}</span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Modal Footer Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-slate-50 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            Close
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onReplace(document)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100"
            >
              <Upload size={14} />
              <span>Replace Document</span>
            </button>
            <button
              type="button"
              onClick={() => onRetry(document)}
              disabled={isRetrying}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-700 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-800 disabled:opacity-50"
            >
              {isRetrying ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
              <span>Retry Processing</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
