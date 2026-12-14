import { Link } from 'react-router-dom';
import { FileText, ExternalLink, CheckCircle2, AlertTriangle, AlertCircle } from 'lucide-react';
import type { EvidenceItem } from '../../types/history';
import { useSettings } from '../../context/SettingsContext';

/* ──────────────────────────────────────────────────────────────────────────────
 *  EvidenceSourcesList — grounded document evidence with page links.
 *  Connects dynamically to Evidence & Verification preferences in Settings.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  evidence: EvidenceItem[];
}

export function EvidenceSourcesList({ evidence }: Props) {
  const { settings } = useSettings();
  const {
    displayMode,
    showPageNumbers,
    showEvidenceExcerpts,
    enableSourceTraceNavigation,
  } = settings.evidence;

  const isCompact = displayMode === 'compact';

  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-4">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
          <FileText size={16} className="text-blue-600" /> Evidence Sources & Citations
        </div>
        <span className="text-xs font-semibold text-slate-600">
          {evidence.length} Verifiable Passages
        </span>
      </div>

      <div className="space-y-3">
        {evidence.map((item) => (
          <div
            key={item.id}
            className={`rounded-xl border border-slate-200/80 bg-slate-50/50 transition hover:bg-white hover:shadow-xs ${
              isCompact ? 'p-3 space-y-1.5' : 'p-4 space-y-2.5'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileText size={14} className="text-blue-600" />
                <span className="text-xs font-bold text-slate-900">{item.documentTitle}</span>
                <span className="rounded bg-slate-200/70 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
                  {item.documentType}
                </span>
                {showPageNumbers && (
                  <span className="rounded bg-blue-50 border border-blue-100 px-1.5 py-0.5 text-[10px] font-mono text-blue-700">
                    Page {item.page}
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {item.status === 'VERIFIED' ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
                    <CheckCircle2 size={11} /> Verified ({Math.round(item.confidenceScore * 100)}%)
                  </span>
                ) : item.status === 'CONFLICTING' ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-[10px] font-bold text-rose-700">
                    <AlertCircle size={11} /> Conflicting Evidence
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[10px] font-bold text-amber-700">
                    <AlertTriangle size={11} /> Unverified
                  </span>
                )}

                {enableSourceTraceNavigation && (
                  <Link
                    to={`/documents/${item.documentId}?page=${item.page}`}
                    className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1 text-xs font-semibold text-white shadow-xs hover:bg-blue-700"
                  >
                    View Page {item.page} <ExternalLink size={11} />
                  </Link>
                )}
              </div>
            </div>

            {showEvidenceExcerpts && (
              <p className="text-xs italic leading-relaxed text-slate-700 border-l-2 border-blue-500 pl-3 py-0.5 bg-white rounded-r-md">
                "{item.quote}"
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
