import { Clock, CheckCircle2 } from 'lucide-react';
import type { AnalysisRecordDetail } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  AnalysisPipelineStatus — audit history record timeline.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  pipeline: AnalysisRecordDetail['pipelineStatus'];
}

export function AnalysisPipelineStatus({ pipeline }: Props) {
  const steps = [
    { label: 'Created', timestamp: pipeline.created },
    { label: 'Retrieved', timestamp: pipeline.retrieved },
    { label: 'Analyzed', timestamp: pipeline.analyzed },
    { label: 'Verified', timestamp: pipeline.verified },
    { label: 'Completed', timestamp: pipeline.completed },
  ];

  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm space-y-3">
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
        <Clock size={15} className="text-blue-600" /> Audit Timeline Record
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-1">
        {steps.map((step) => (
          <div
            key={step.label}
            className="flex flex-col rounded-xl border border-slate-200 bg-slate-50/60 p-2.5 text-center"
          >
            <div className="flex items-center justify-center gap-1 text-[11px] font-bold text-slate-900">
              <CheckCircle2 size={12} className="text-emerald-600" />
              <span>{step.label}</span>
            </div>
            <span className="mt-1 text-[10px] text-slate-500 font-mono truncate" title={step.timestamp}>
              {step.timestamp}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
