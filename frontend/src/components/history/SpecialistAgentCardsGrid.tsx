import { Shield, FileText, ChevronRight, AlertCircle } from 'lucide-react';
import type { AgentFinding } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  SpecialistAgentCardsGrid — 5 specialist agent cards.
 *  Clicking "View Analysis" opens a popup modal.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  agents: AgentFinding[];
  onOpenAgentModal: (agent: AgentFinding) => void;
}

export function SpecialistAgentCardsGrid({ agents, onOpenAgentModal }: Props) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-slate-900">Specialist Agent Contributions</h3>
        <span className="text-xs text-slate-500">{agents.length} Autonomous Agents</span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {agents.map((agent) => (
          <div
            key={agent.agentId}
            className="flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm transition hover:shadow-md hover:border-blue-300"
          >
            <div className="space-y-3">
              {/* Header */}
              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 border border-blue-100">
                  <Shield size={18} />
                </div>
                <div className="min-w-0 flex-1">
                  <h4 className="text-xs font-bold text-slate-900 truncate">{agent.agentName}</h4>
                  <p className="text-[10px] font-medium text-slate-500 truncate">{agent.role}</p>
                </div>
              </div>

              {/* Summary Finding */}
              <p className="text-xs text-slate-700 leading-relaxed line-clamp-3 bg-slate-50/70 p-3 rounded-xl border border-slate-100">
                {agent.summaryFinding}
              </p>

              {/* Stats badges */}
              <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                <span className="inline-flex items-center gap-1 font-semibold text-slate-700 bg-slate-100 px-2 py-0.5 rounded-md">
                  <FileText size={11} className="text-blue-600" /> {agent.evidenceCount} sources
                </span>
                {agent.constraints.length > 0 && (
                  <span className="inline-flex items-center gap-1 font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded-md">
                    <AlertCircle size={11} /> {agent.constraints.length} constraints
                  </span>
                )}
              </div>
            </div>

            {/* Modal Trigger Button */}
            <div className="pt-4 border-t border-slate-100 mt-4">
              <button
                onClick={() => onOpenAgentModal(agent)}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-blue-50 hover:text-blue-700 hover:border-blue-200"
              >
                View Analysis <ChevronRight size={14} />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
