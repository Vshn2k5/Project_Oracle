import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { X, RotateCcw, AlertCircle, CheckCircle2 } from 'lucide-react';
import { historyApi } from '../../services/api/historyApi';

/* ──────────────────────────────────────────────────────────────────────────────
 *  RerunConfirmationModal — re-running analysis confirmation modal.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  analysisId: string | null;
  onClose: () => void;
}

export function RerunConfirmationModal({ analysisId, onClose }: Props) {
  const navigate = useNavigate();
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!analysisId) return null;

  const handleRerun = async () => {
    setIsSubmitting(true);
    try {
      const res = await historyApi.rerunAnalysis(analysisId);
      onClose();
      // Navigate to Ask Oracle or the new record
      navigate(`/ask?rerunId=${res.newAnalysisId}`);
    } catch {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs transition-opacity"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative z-10 w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl space-y-4">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 border border-blue-100">
              <RotateCcw size={20} />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">Re-run Analysis</h3>
              <p className="text-xs text-slate-500 font-mono">Record: {analysisId}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X size={18} />
          </button>
        </div>

        <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-3.5 text-xs leading-relaxed text-blue-900 font-medium">
          <p className="flex items-start gap-2">
            <AlertCircle size={15} className="mt-0.5 shrink-0 text-blue-600" />
            <span>
              Re-running this analysis will create a <strong>NEW analysis record</strong>. The existing analysis record will remain completely unchanged in the history archive.
            </span>
          </p>
        </div>

        <p className="text-xs text-slate-600 leading-relaxed">
          Oracle will re-evaluate current evidence documents, Knowledge Graph entity relationships, and run fresh multi-agent synthesis using the latest parameters.
        </p>

        <div className="flex items-center justify-end gap-3 pt-2">
          <button
            onClick={onClose}
            disabled={isSubmitting}
            className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            onClick={() => void handleRerun()}
            disabled={isSubmitting}
            className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
          >
            {isSubmitting ? (
              <>
                <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                Creating New Analysis...
              </>
            ) : (
              <>
                <CheckCircle2 size={14} /> Confirm & Re-run
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
