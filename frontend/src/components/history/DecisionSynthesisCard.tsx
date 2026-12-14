import { Network, Cpu } from 'lucide-react';
import type { AnalysisRecordDetail } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  DecisionSynthesisCard — synthesis integration across specialist agents.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  synthesis: AnalysisRecordDetail['decisionSynthesis'];
}

export function DecisionSynthesisCard({ synthesis }: Props) {
  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-4">
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
        <Network size={16} className="text-blue-600" /> Decision Synthesis & Multi-Agent Integration
      </div>

      <p className="text-xs leading-relaxed text-slate-700">{synthesis.summary}</p>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 pt-2">
        {synthesis.agentContributions.map((contrib) => (
          <div
            key={contrib.agentName}
            className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 space-y-1"
          >
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
              <Cpu size={13} className="text-blue-600" /> {contrib.agentName}
            </div>
            <p className="text-[10px] font-semibold text-slate-500">{contrib.role}</p>
            <p className="text-[11px] leading-snug text-slate-700 pt-1">{contrib.keyInsight}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
