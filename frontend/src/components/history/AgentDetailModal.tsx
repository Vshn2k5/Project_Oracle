import { Link, useNavigate } from 'react-router-dom';
import { X, FileText, GitBranch, Shield, AlertCircle } from 'lucide-react';
import type { AgentFinding } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  AgentDetailModal — popup modal inspecting a specialist agent's finding.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  agent: AgentFinding | null;
  onClose: () => void;
  analysisId: string;
}

export function AgentDetailModal({ agent, onClose, analysisId }: Props) {
  const navigate = useNavigate();
  if (!agent) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs transition-opacity"
        onClick={onClose}
      />

      {/* Modal Card */}
      <div className="relative z-10 flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl border border-slate-200 bg-white shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50/80 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 border border-blue-100">
              <Shield size={20} />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">{agent.agentName}</h3>
              <p className="text-xs font-medium text-slate-500">{agent.role}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close modal"
          >
            <X size={18} />
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5 text-xs text-slate-800">
          {/* Summary Finding */}
          <div>
            <h4 className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">
              Specialist Finding
            </h4>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 leading-relaxed text-slate-900 font-medium">
              {agent.summaryFinding}
            </div>
          </div>

          {/* Key Factors */}
          {agent.keyFactors && agent.keyFactors.length > 0 && (
            <div>
              <h4 className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">
                Key Factors & Observations
              </h4>
              <ul className="space-y-1.5">
                {agent.keyFactors.map((factor, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-slate-700">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-600" />
                    <span className="leading-normal">{factor}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Constraints */}
          {agent.constraints && agent.constraints.length > 0 && (
            <div>
              <h4 className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">
                Identified Constraints & Risks
              </h4>
              <ul className="space-y-1.5">
                {agent.constraints.map((constraint, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-slate-700">
                    <AlertCircle size={13} className="mt-0.5 shrink-0 text-amber-500" />
                    <span className="leading-normal">{constraint}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Source Documents */}
          {agent.sourceDocuments && agent.sourceDocuments.length > 0 && (
            <div>
              <h4 className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-2">
                Supporting Source Documents & Pages ({agent.evidenceCount} sources)
              </h4>
              <div className="space-y-2">
                {agent.sourceDocuments.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3 shadow-xs"
                  >
                    <div className="flex items-center gap-2">
                      <FileText size={14} className="text-blue-600" />
                      <span className="font-semibold text-slate-900">{doc.title}</span>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {doc.pages.map((p) => (
                        <Link
                          key={p}
                          to={`/documents/${doc.id}?page=${p}`}
                          onClick={onClose}
                          className="rounded-lg bg-blue-50 border border-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-700 hover:bg-blue-100"
                        >
                          Page {p}
                        </Link>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50/80 px-6 py-3.5">
          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                onClose();
                navigate(`/graph?queryId=${analysisId}`);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-100"
            >
              <GitBranch size={13} /> View Knowledge Graph
            </button>
          </div>
          <button
            onClick={onClose}
            className="rounded-xl bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-slate-800"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
